import json
from datetime import date
from pathlib import Path
from flask import Blueprint, jsonify, request

usage = Blueprint('usage_api', __name__, url_prefix='/api')

DATA_FILE = Path(__file__).resolve().parent.parent / 'data' / 'service-usage.json'


def parse_date_filter(parameter):
    value = request.args.get(parameter, '').strip()
    if not value:
        return None, None

    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return None, f'{parameter} must use YYYY-MM-DD format.'

    if parsed.isoformat() != value:
        return None, f'{parameter} must use YYYY-MM-DD format.'

    return parsed.isoformat(), None


@usage.route('/usage', methods=['GET'])
def get_usage():
    start_date, error = parse_date_filter('start_date')
    if error:
        return jsonify({'error': error}), 400

    end_date, error = parse_date_filter('end_date')
    if error:
        return jsonify({'error': error}), 400

    if start_date and end_date and start_date > end_date:
        return jsonify({'error': 'start_date must be on or before end_date.'}), 400

    with open(DATA_FILE, 'r', encoding='utf-8') as f:
        raw_rows = json.load(f)

    seen = set()
    rows = []
    notes = []

    for row in raw_rows:
        date = row['date'].strip()
        service = row['service'].strip()

        # Skip mislabeled row ('Payments-API' is uppercase)
        if service != service.lower():
            notes.append(f"Excluded {date} '{service}' (mislabeled service name).")
            continue

        # Skip duplicate rows
        key = (date, service)
        if key in seen:
            notes.append(f"Removed duplicate: {service} on {date}.")
            continue
        seen.add(key)

        # Preserve negative cost and note it (excluded from total on frontend)
        cost = float(row['cost_usd'])
        if cost < 0:
            notes.append(f"Negative cost: {service} on {date} ({cost}; preserved as-is, excluded from total cost).")

        # Note missing latency (keep the row)
        if row['p95_ms'] is None:
            notes.append(f"Missing p95_ms: {service} on {date} (excluded from latency average).")

        rows.append({
            **row,
            'date': date,
            'service': service,
            'cost_usd': round(cost, 2),
        })

    # Sort by date, then service
    rows.sort(key=lambda r: (r['date'], r['service']))

    services = sorted({r['service'] for r in rows})
    all_dates = sorted({r['date'] for r in rows})
    available_range = {
        'start_date': all_dates[0] if all_dates else None,
        'end_date': all_dates[-1] if all_dates else None,
    }

    # Report any missing (date, service) pairs
    for date in all_dates:
        for service in services:
            if (date, service) not in seen:
                notes.append(f"Missing row: {service} on {date}.")

    service_filter = request.args.get('service', '').strip().lower()
    filtered_rows = [
        row for row in rows
        if (not start_date or row['date'] >= start_date)
        and (not end_date or row['date'] <= end_date)
    ]
    trend_rows = filtered_rows
    if service_filter:
        filtered_rows = [r for r in filtered_rows if r['service'] == service_filter]

    response = {
        'services': services,
        'notes': notes,
        'rows': filtered_rows,
        'available_range': available_range,
    }
    if service_filter:
        response['trend_rows'] = trend_rows

    return jsonify(response), 200
