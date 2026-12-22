# Nearby incident queries

The web Map tab now queries one selected location. Choose coordinates or use device
location, set a radius (100–50,000 meters) and an inclusive UTC date range, then
select **Search area**. Clicking the map searches that point with the current filters.
Changes to fields take effect on search; the applied query is displayed separately.

## Data sources

CrimeoMeter is the default. Set `CRIMEOMETER_API_KEY` in `backend/.env` (copy
`.env.example`), then restart the backend. Obtain a replacement credential from
the provider if the old committed credential was active; removing it from code
does not revoke it. No credential is embedded in the frontend or source.

Local-file mode must be explicitly selected. The bundled CSV has unverified
provenance and records dated May–July 2025. It is not live data or an automatic
fallback. Filtering does not establish the accuracy of these records. Use an
appropriate date range to inspect that file. For reproducible tests, fixtures are
generated in temporary files and never served by the running application.

## API

`GET /api/incidents?lat=43.0731&lon=-89.4012&radius_m=5000&days=30`

Alternatively supply `start_date=YYYY-MM-DD&end_date=YYYY-MM-DD` instead of `days`.
Both dates are required and interpreted in UTC, including the end date through
23:59:59.999999 (capped at the present instant). Maximum range: 366 days.
Use `source=local` only for explicit local-file queries.

The response is an object containing `status`, `incidents`, `query`, `source`,
`retrieved_at`, `latest_incident_at`, `coverage`, `complete`, and `message`.

- `200 ok`: the available source response was processed; zero matches does not
  establish safety or source coverage.
- `200 partial`: additional provider pages may exist, pagination is unknown, or
  malformed records were excluded. Only the first provider page is fetched to
  bound API usage. Counts are returned matches, not total incidents in the area.
- `400 invalid_query`: invalid/missing coordinates, radius, source, or dates.
- `503 unavailable`: missing credentials, timeout, provider error, or unreadable
  local file. No synthetic or silently stale records are substituted.

`retrieved_at` records retrieval time, not when the source last refreshed.
`latest_incident_at` is the newest incident among returned matches. Geographic
coverage remains unknown. Radius and timestamps are checked locally even when
the provider applies its own filters.

`/api/nearby-crimes` and `/api/live-crimes` are aliases with the **same object
response**, replacing their old bare arrays. The active web map uses `/api/incidents`.
The legacy safety endpoint no longer labels missing data as safe. Community
reports, clustering, and notifications are separate future milestones; they are
not overlaid on the new filtered map as if they met its date/source filters.

## Tests

From `backend`, with dependencies installed:

```sh
python -m unittest discover -s tests -v
```

Tests cover radius/date boundaries, zero coordinates, the international date
line, invalid inputs, unavailable providers, partial pages, and explicit local
mode. No provider credentials or network requests are required.
