"""Read saved Madison reports and sync history without fetching or writing data."""

import sqlite3
from contextlib import closing
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request

madison_api = Blueprint('madison', __name__)
DEFAULT_DATABASE = Path(__file__).resolve().parent / 'madison.sqlite3'
COVERAGE = 'Selected published Madison Police reports; not live or comprehensive. Locations may be missing or approximate.'
RUN_FIELDS = 'id, started_at, finished_at, status, report_count'


def run_dict(row):
    return dict(row) if row else None


@madison_api.get('/api/madison/reports')
def reports():
    try:
        limit = int(request.args.get('limit', '20'))
        offset = int(request.args.get('offset', '0'))
        if not 1 <= limit <= 100 or not 0 <= offset <= 1000000:
            raise ValueError
    except ValueError:
        return jsonify(error='limit must be 1–100 and offset must be 0–1000000 (integers).'), 400

    database = Path(current_app.config.get('MADISON_DATABASE') or DEFAULT_DATABASE).resolve()
    try:
        # mode=ro prevents a missing path from silently becoming an empty database.
        with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True, timeout=2)) as connection:
            connection.row_factory = sqlite3.Row
            connection.execute('BEGIN')  # Reports/count/status share a consistent snapshot.
            tables = {row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )}
            if not tables.intersection({'madison_reports', 'madison_sync_runs'}):
                raise sqlite3.OperationalError('Madison schema is not initialized')
            latest = success = None
            if 'madison_sync_runs' in tables:
                latest = connection.execute(
                    f'SELECT {RUN_FIELDS} FROM madison_sync_runs ORDER BY id DESC LIMIT 1'
                ).fetchone()
                success = connection.execute(
                    f"SELECT {RUN_FIELDS} FROM madison_sync_runs WHERE status='succeeded' ORDER BY finished_at DESC, id DESC LIMIT 1"
                ).fetchone()
            items, total = [], 0
            if 'madison_reports' in tables:
                total = connection.execute('SELECT count(*) FROM madison_reports').fetchone()[0]
                items = [dict(row) for row in connection.execute(
                    'SELECT * FROM madison_reports ORDER BY occurred_at DESC, source, source_id LIMIT ? OFFSET ?',
                    (limit, offset),
                )]
            return jsonify(
                reports=items, total=total, limit=limit, offset=offset,
                has_more=offset + len(items) < total,
                coverage=COVERAGE,
                sync={'latest_run': run_dict(latest), 'last_success': run_dict(success)},
            )
    except sqlite3.Error:
        current_app.logger.warning('Madison report database is unavailable', exc_info=True)
        return jsonify(error='Saved Madison reports are unavailable. Configure the database and run a sync.'), 503
