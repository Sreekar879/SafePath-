"""Fetch and save one Madison listing, recording each sync attempt in SQLite."""

import argparse
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone

from madison_reports import MadisonSourceError, fetch_reports
from madison_storage import save_snapshot_in_transaction

SCHEMA = """
CREATE TABLE IF NOT EXISTS madison_sync_runs (
    id INTEGER PRIMARY KEY,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL CHECK (status IN ('running', 'succeeded', 'failed')),
    report_count INTEGER,
    error TEXT
)
"""


def now():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds')


def sync_reports(database):
    """Persist success with the report batch atomically; retain prior data on failure."""
    with closing(sqlite3.connect(database)) as connection:
        with connection:
            connection.execute(SCHEMA)
            run_id = connection.execute(
                "INSERT INTO madison_sync_runs (started_at, status) VALUES (?, 'running')",
                (now(),),
            ).lastrowid
        try:
            snapshot = fetch_reports()  # No write transaction held during network I/O.
            with connection:
                count = save_snapshot_in_transaction(connection, snapshot)
                connection.execute(
                    "UPDATE madison_sync_runs SET status='succeeded', finished_at=?, report_count=? WHERE id=?",
                    (now(), count, run_id),
                )
        except Exception as exc:
            # The report transaction has rolled back before failure is recorded.
            try:
                with connection:
                    connection.execute(
                        "UPDATE madison_sync_runs SET status='failed', finished_at=?, error=? WHERE id=?",
                        (now(), f'{type(exc).__name__}: {exc}'[:1000], run_id),
                    )
            except sqlite3.Error as status_error:
                raise RuntimeError('Sync failed and its failure status could not be saved.') from status_error
            raise
        return {'run_id': run_id, 'status': 'succeeded', 'report_count': count}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', required=True, help='SQLite file to create or update')
    args = parser.parse_args(argv)
    try:
        result = sync_reports(args.database)
    except (MadisonSourceError, sqlite3.Error, ValueError, KeyError, TypeError, RuntimeError) as exc:
        parser.exit(1, f'Sync failed: {exc}\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
