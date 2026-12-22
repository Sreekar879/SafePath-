import contextlib
import io
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from madison_reports import MadisonSourceError
from madison_sync import main, sync_reports
from test_madison_storage import REPORT, snapshot


class MadisonSyncTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.database = Path(self.temp.name) / 'sync.sqlite3'

    def query(self, sql):
        with contextlib.closing(sqlite3.connect(self.database)) as connection:
            return connection.execute(sql).fetchall()

    @patch('madison_sync.fetch_reports', return_value=snapshot(REPORT))
    def test_repeated_success_records_runs_without_duplicate_reports(self, fetch):
        self.assertEqual(sync_reports(self.database)['report_count'], 1)
        sync_reports(self.database)
        self.assertEqual(self.query('SELECT count(*) FROM madison_reports'), [(1,)])
        self.assertEqual(self.query('SELECT status, report_count, error FROM madison_sync_runs'),
                         [('succeeded', 1, None), ('succeeded', 1, None)])
        self.assertTrue(all(start and end for start, end in self.query(
            'SELECT started_at, finished_at FROM madison_sync_runs')))

    @patch('madison_sync.fetch_reports')
    def test_fetch_failure_keeps_reports_and_last_success(self, fetch):
        fetch.return_value = snapshot(REPORT)
        sync_reports(self.database)
        fetch.side_effect = MadisonSourceError('Source unavailable')
        with self.assertRaises(MadisonSourceError):
            sync_reports(self.database)
        self.assertEqual(self.query('SELECT title FROM madison_reports'), [(REPORT['title'],)])
        runs = self.query('SELECT status, report_count, error FROM madison_sync_runs ORDER BY id')
        self.assertEqual(runs[0], ('succeeded', 1, None))
        self.assertEqual(runs[1], ('failed', None, 'MadisonSourceError: Source unavailable'))

    @patch('madison_sync.fetch_reports')
    def test_storage_failure_rolls_back_and_records_failure(self, fetch):
        fetch.return_value = snapshot(REPORT)
        sync_reports(self.database)
        fetch.return_value = snapshot(
            {**REPORT, 'title': 'Must roll back'},
            {**REPORT, 'source_id': 'invalid', 'title': None},
            retrieved='2026-12-04T12:00:00Z',
        )
        with self.assertRaises(sqlite3.IntegrityError):
            sync_reports(self.database)
        self.assertEqual(self.query('SELECT title FROM madison_reports'), [(REPORT['title'],)])
        self.assertEqual(self.query('SELECT status FROM madison_sync_runs ORDER BY id'),
                         [('succeeded',), ('failed',)])

    @patch('madison_sync.fetch_reports', return_value=snapshot(REPORT))
    def test_success_status_write_failure_rolls_back_reports(self, fetch):
        sync_reports(self.database)
        with sqlite3.connect(self.database) as connection:
            connection.execute("""CREATE TRIGGER reject_success BEFORE UPDATE ON madison_sync_runs
                WHEN NEW.status = 'succeeded' BEGIN SELECT RAISE(ABORT, 'test failure'); END""")
        fetch.return_value = snapshot({**REPORT, 'title': 'Must roll back'}, retrieved='2026-12-04T12:00:00Z')
        with self.assertRaises(sqlite3.IntegrityError):
            sync_reports(self.database)
        self.assertEqual(self.query('SELECT title FROM madison_reports'), [(REPORT['title'],)])
        self.assertEqual(self.query('SELECT status FROM madison_sync_runs ORDER BY id'),
                         [('succeeded',), ('failed',)])

    @patch('madison_sync.fetch_reports', side_effect=MadisonSourceError('Unavailable'))
    def test_cli_failure_returns_nonzero_and_persists_failure(self, fetch):
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            with self.assertRaises(SystemExit) as result:
                main(['--database', str(self.database)])
        self.assertEqual(result.exception.code, 1)
        self.assertIn('Sync failed', errors.getvalue())
        self.assertEqual(self.query('SELECT status FROM madison_sync_runs'), [('failed',)])

    @patch('madison_sync.fetch_reports')
    def test_inaccessible_database_fails_before_fetch(self, fetch):
        with self.assertRaises(sqlite3.OperationalError):
            sync_reports(Path(self.temp.name) / 'missing' / 'db.sqlite3')
        fetch.assert_not_called()
