"""Transactional storage for snapshots produced by madison_reports.py."""

import argparse
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS madison_reports (
    source TEXT NOT NULL CHECK (source = 'madison_police'),
    source_id TEXT NOT NULL CHECK (length(source_id) > 0),
    source_url TEXT NOT NULL,
    title TEXT NOT NULL,
    occurred_at TEXT NOT NULL,
    updated_date TEXT,
    address TEXT,
    first_seen_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    PRIMARY KEY (source, source_id)
)
"""
UPSERT = """
INSERT INTO madison_reports (
    source, source_id, source_url, title, occurred_at, updated_date, address,
    first_seen_at, last_seen_at
) VALUES (
    :source, :source_id, :source_url, :title, :occurred_at, :updated_date, :address,
    :retrieved_at, :retrieved_at
)
ON CONFLICT (source, source_id) DO UPDATE SET
    source_url = excluded.source_url,
    title = excluded.title,
    occurred_at = excluded.occurred_at,
    updated_date = excluded.updated_date,
    address = excluded.address,
    last_seen_at = excluded.last_seen_at
WHERE excluded.last_seen_at > madison_reports.last_seen_at
"""


def save_snapshot(database, snapshot):
    """Save an entire normalized snapshot or roll back all its report changes.

    Newer retrievals replace report details. Replayed/older snapshots cannot
    overwrite them. Reports absent from this partial listing are retained.
    Returns the number of distinct source IDs submitted, not newly inserted rows.
    """
    retrieved = datetime.fromisoformat(snapshot['retrieved_at'].replace('Z', '+00:00'))
    if retrieved.tzinfo is None:
        raise ValueError('retrieved_at must include a timezone')
    with closing(sqlite3.connect(database)) as connection:
        with connection:
            return save_snapshot_in_transaction(connection, snapshot)


def save_snapshot_in_transaction(connection, snapshot):
    """Write using the caller's transaction, without committing or closing it."""
    retrieved = datetime.fromisoformat(snapshot['retrieved_at'].replace('Z', '+00:00'))
    if retrieved.tzinfo is None:
        raise ValueError('retrieved_at must include a timezone')
    retrieved_at = retrieved.astimezone(timezone.utc).isoformat(timespec='microseconds')
    reports = snapshot['reports']
    if not isinstance(reports, list):
        raise ValueError('reports must be a list')
    count = len({(report['source'], report['source_id']) for report in reports})
    connection.execute(SCHEMA)
    for report in reports:
        connection.execute(UPSERT, {**report, 'retrieved_at': retrieved_at})
    return count


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot', type=Path, help='JSON output from madison_reports.py')
    parser.add_argument('--database', required=True, help='SQLite file to create or update')
    args = parser.parse_args()
    try:
        snapshot = json.loads(args.snapshot.read_text())
        count = save_snapshot(args.database, snapshot)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, sqlite3.Error) as exc:
        parser.exit(1, f'Import failed: {exc}\n')
    print(f'Imported snapshot containing {count} distinct reports.')
