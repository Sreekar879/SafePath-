# Madison reports — slice 1

Run from `backend` after installing requirements:

```sh
python madison_reports.py
python -m unittest discover -s tests -q
```

This read-only command fetches one page from the official Madison Police
incident-report listing and prints JSON. It retains source links, UTC incident
timestamps, optional update dates, and published address text. Source URLs identify
reports and duplicates on the page are collapsed. An update date is not a
publication date; the listing does not supply original publication timestamps.
Retrieval time is not incident time or a guarantee of source freshness.

Missing addresses remain null. Addresses can be approximate, and the listing also
contains announcements; records must not automatically become crime markers.
The listing is selected published reports, not all incidents or live coverage.
There is no documented API contract for this HTML parser. Network errors, changed
markup, and malformed rows fail explicitly instead of looking like zero incidents.
The command makes one request, has timeouts, and does not retry automatically.

This slice adds no API routes, database writes, scheduler, geocoding, or UI changes.
Small follow-ups:
1. SQLite storage and idempotent updates keyed by source ID.
2. Manual sync with persisted success/failure status, then scheduled refresh.
3. Read-only reports endpoint and list UI.
4. Location resolution with precision labels, then map integration.

Tests use synthetic HTML and mocked HTTP. Manually verify against the public
listing when changing the parser; offline tests cannot detect upstream changes.
