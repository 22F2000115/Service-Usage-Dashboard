import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app import create_app


@pytest.fixture
def client():
    app = create_app()
    app.config.update(TESTING=True)

    with app.test_client() as test_client:
        yield test_client


def test_usage_deduplicates_rows_and_reports_missing_service_day(client):
    response = client.get('/api/usage')

    assert response.status_code == 200
    payload = response.get_json()
    rows = payload['rows']

    payment_rows = [
        row for row in rows
        if row['date'] == '2026-10-12' and row['service'] == 'payments-api'
    ]
    assert len(payment_rows) == 1
    assert 'Removed duplicate: payments-api on 2026-10-12.' in payload['notes']
    assert 'Missing row: web-gateway on 2026-10-19.' in payload['notes']


def test_service_filter_returns_only_requested_service(client):
    response = client.get('/api/usage?service=reports')

    assert response.status_code == 200
    payload = response.get_json()
    rows = payload['rows']
    assert len(rows) == 30
    assert {row['service'] for row in rows} == {'reports'}
    assert len(payload['trend_rows']) == 239


def test_date_range_includes_both_boundaries(client):
    response = client.get('/api/usage?start_date=2026-10-10&end_date=2026-10-11')

    assert response.status_code == 200
    payload = response.get_json()
    assert {row['date'] for row in payload['rows']} == {'2026-10-10', '2026-10-11'}
    assert len(payload['rows']) == 16
    assert payload['available_range'] == {
        'start_date': '2026-10-01',
        'end_date': '2026-10-30',
    }


def test_date_range_can_be_combined_with_service_filter(client):
    response = client.get(
        '/api/usage?service=reports&start_date=2026-10-10&end_date=2026-10-12'
    )

    assert response.status_code == 200
    rows = response.get_json()['rows']
    assert len(rows) == 3
    assert {row['service'] for row in rows} == {'reports'}
    assert {row['date'] for row in rows} == {
        '2026-10-10',
        '2026-10-11',
        '2026-10-12',
    }


@pytest.mark.parametrize(
    'query',
    [
        'start_date=2026-02-30',
        'start_date=2026-10-20&end_date=2026-10-10',
    ],
)
def test_invalid_date_ranges_return_bad_request(client, query):
    response = client.get(f'/api/usage?{query}')

    assert response.status_code == 400
    assert 'error' in response.get_json()
