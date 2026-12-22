# Madison reports — fetching, storage, and sync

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

## Slice 2: SQLite storage

Import the fetcher's JSON into an explicitly selected database (from `backend`):

```sh
python madison_reports.py > /tmp/madison-snapshot.json && python madison_storage.py /tmp/madison-snapshot.json --database madison.sqlite3
```

`save_snapshot(database, snapshot)` stores normalized reports in a separate
`madison_reports` table. It does not modify existing community-report tables.
The `(source, source_id)` primary key prevents duplicate reports. Newer retrievals
replace saved details, including null addresses; equal or older retrievals do not
replace newer data. First-seen time records the first successful local import,
while last-seen time records the latest imported retrieval containing that report.
Neither is the original publication time. A source URL changing creates a new ID;
this does not deduplicate different reports about the same real-world event.

Each batch is transactional: a failed report write rolls back every report change
in that batch. Reports missing from later listing pages are retained because the
listing is partial. The importer expects JSON from our fetcher, not arbitrary
user-submitted report data. Its count is distinct submitted reports, not new rows.
Tests use temporary SQLite files and never modify the app's database.

## Slice 3: one-command sync

From `backend`:

```sh
python madison_sync.py --database madison.sqlite3
```

The command fetches one listing and saves it without an intermediate JSON file.
It prints JSON with the run ID, status, and distinct submitted report count on
success; failures print to stderr and exit nonzero. There are no automatic retries.

`madison_sync_runs` records each attempt's start/end times, status, report count,
and a bounded error message. A running attempt is saved before network access.
Report writes and the successful status commit together in one transaction.
On failure, report changes roll back and the failed status is saved separately;
previous reports and successful run history remain available.

An interrupted process can leave a `running` row, which means incomplete, not
successful. An inaccessible/locked/full database can prevent status recording;
the command still fails explicitly. Run history is retained without pruning in
this slice. Only the sync command records runs; standalone snapshot imports do not.

No API, scheduler, geocoding, or UI changes are included. Small follow-ups:
1. Read-only reports and sync-status endpoint, then list UI.
2. Scheduled refresh.
3. Location resolution with precision labels, then map integration.

Tests use synthetic HTML and mocked HTTP. Manually verify against the public
listing when changing the parser; offline tests cannot detect upstream changes.
