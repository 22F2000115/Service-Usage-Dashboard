# Service Usage Dashboard

A small full-stack dashboard for reviewing the supplied usage snapshot from October 1–30, 2026, across eight services. It is designed to help an operations lead quickly compare error rates, latency, and cost, then investigate a service’s daily records.

## Features

- Summary cards for overall error rate, the mean of available service-day p95 readings, and total cost.
- Service and inclusive date-range filters that update the displayed records and summary metrics.
- A daily usage table with request counts, error rates, p95 latency, and cost by service and region.
- An alert for a service whose error rate has increased across two complete, consecutive seven-day windows.
- Dataset-wide notes for duplicate, missing, or unusual values.

## Technology

| Technology | Use in this project | Why it fits |
| --- | --- | --- |
| Python and Flask | Backend API | Flask provides a small way to serve the supplied JSON through a REST-style endpoint. A Blueprint keeps the usage route separate from app setup. |
| Vue 3 and Vite | Dashboard interface | Vue handles the interactive filter and computed metrics in one page. Vite provides the development server and production build without requiring a larger frontend framework. |
| Axios | Frontend API requests | Axios makes the dashboard’s request to the Flask endpoint and exposes the returned JSON as response data. |
| JSON | Source dataset | The supplied data is a fixed, read-only snapshot, so a database and write API are unnecessary for this project. |
| pytest | Backend checks | A couple of focused tests cover data handling and the service filter. |

## Project structure

```text
backend/
  app.py
  controllers/
    usage.py
  data/
    service-usage.json
  tests/
    test_usage.py
  requirements.txt
frontend/
  src/
    views/
      DashboardView.vue
    style.css
  package.json
  vite.config.ts
run.py
```

The data flow is:

```text
service-usage.json → Flask /api/usage → Axios → Vue dashboard
```

## Requirements

- Python 3.9 or newer.
- Node.js and npm. The frontend package declares support for Node `^22.18.0` or `>=24.12.0`.

## Run locally

Run the command from the project root. The launcher creates the backend virtual environment and installs the Python requirements when needed. It installs frontend dependencies when `frontend/node_modules` is missing, starts Flask and Vite, and opens the dashboard after both servers respond.

Windows PowerShell:

```powershell
py run.py
```

macOS or Linux:

```sh
python3 run.py
```

Press `Ctrl+C` in the terminal to stop both servers.

## API

`GET /api/usage` returns an object with:

- `services`: the available service names.
- `rows`: the cleaned usage records.
- `notes`: dataset-wide data quality notes.
- `available_range`: the earliest and latest dates in the supplied dataset.

Filter by service and/or inclusive date bounds:

```text
GET /api/usage?service=reports&start_date=2026-10-10&end_date=2026-10-20
```

The date parameters use `YYYY-MM-DD` format and are optional. An invalid date or a start date after the end date returns HTTP 400 with an error message. Each row includes `date`, `service`, `region`, `requests`, `errors`, `p95_ms`, and `cost_usd`. When a service is selected, `trend_rows` contains all services within the selected date bounds so the all-service alert can still be calculated.

## Data handling and metric definitions

- The exact duplicate `payments-api` record for October 12 is removed so it does not inflate totals.
- The conflicting `Payments-API` casing variant for October 19 is excluded and reported as a mislabeled service row.
- The missing `web-gateway` record for October 19 is reported; the dashboard does not invent a replacement value.
- The two rows with a null `p95_ms` (October 5 `media-resize` and October 15 `auth-api`) remain visible with no latency value. They are omitted from the mean latency calculation.
- The negative `search` cost on October 9 (`-$130.28`) is preserved in the table and reported. It is excluded from the total cost card.
- Error rate is calculated from the sum of errors divided by the sum of requests in the selected rows.
- The latency card is the mean of available service-day p95 values. It is not a combined 30-day p95 percentile.
- The trend alert compares the latest seven calendar days in the dataset with the preceding seven calendar days. A service is skipped when either window has missing data.

## Tests

After the first run has created the virtual environment, run the backend tests from the project root.

Windows PowerShell:

```powershell
.\backend\.venv\Scripts\python.exe -m pytest backend\tests
```

macOS or Linux:

```sh
backend/.venv/bin/python -m pytest backend/tests
```

The tests check duplicate and missing-row handling, inclusive date bounds, invalid date ranges, and service filtering.

## Scope and next improvement

The dashboard works from the supplied 30-day snapshot. Free-text search is not included.

If I had more time, I would add free-text search so an operations lead could quickly find a service or record in the table.
