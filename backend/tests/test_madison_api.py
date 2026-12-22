import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from flask import Flask
from madison_api import madison_api
from madison_reports import MadisonSourceError
from madison_storage import save_snapshot
from madison_sync import sync_reports
from test_madison_storage import REPORT, snapshot


class MadisonApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.database = Path(self.temp.name) / 'reports.sqlite3'
        app = Flask(__name__)
        app.config.update(TESTING=True, MADISON_DATABASE=str(self.database))
        app.logger.disabled = True
        app.register_blueprint(madison_api)
        self.client = app.test_client()

    def get(self, query=''):
        return self.client.get('/api/madison/reports' + query)

    def test_missing_database_returns_503_without_creating_it(self):
        response = self.get()
        self.assertEqual(response.status_code, 503)
        self.assertFalse(self.database.exists())
        self.assertNotIn(str(self.database), response.get_data(as_text=True))

    def test_invalid_pagination_returns_400(self):
        for query in ('?limit=0', '?limit=101', '?limit=1.5', '?offset=-1', '?offset=1000001', '?offset=abc'):
            with self.subTest(query=query):
                self.assertEqual(self.get(query).status_code, 400)

    def test_stable_pagination_and_nullable_location(self):
        other = {**REPORT, 'source_id': REPORT['source_id'] + '-other'}
        save_snapshot(self.database, snapshot(REPORT, other))
        before = self.database.read_bytes()
        first = self.get('?limit=1').get_json()
        second = self.get('?limit=1&offset=1').get_json()
        self.assertEqual(first['total'], 2)
        self.assertTrue(first['has_more'])
        self.assertFalse(second['has_more'])
        self.assertNotEqual(first['reports'][0]['source_id'], second['reports'][0]['source_id'])
        self.assertIsNone(first['reports'][0]['address'])
        self.assertEqual(first['reports'][0]['source_url'], REPORT['source_url'])
        self.assertEqual(first['sync'], {'latest_run': None, 'last_success': None})
        self.assertEqual(self.get('?offset=20').get_json()['reports'], [])
        self.assertEqual(self.database.read_bytes(), before)

    @patch('madison_sync.fetch_reports')
    def test_failed_refresh_keeps_reports_and_last_success_without_leaking_errors(self, fetch):
        fetch.return_value = snapshot(REPORT)
        sync_reports(self.database)
        fetch.side_effect = MadisonSourceError('internal private detail')
        with self.assertRaises(MadisonSourceError):
            sync_reports(self.database)
        response = self.get()
        data = response.get_json()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(data['reports']), 1)
        self.assertEqual(data['sync']['latest_run']['status'], 'failed')
        self.assertEqual(data['sync']['last_success']['status'], 'succeeded')
        self.assertNotIn('internal private detail', response.get_data(as_text=True))

    @patch('madison_sync.fetch_reports', side_effect=MadisonSourceError('Unavailable'))
    def test_first_sync_failure_is_visible_without_a_reports_table(self, fetch):
        with self.assertRaises(MadisonSourceError):
            sync_reports(self.database)
        data = self.get().get_json()
        self.assertEqual(data['reports'], [])
        self.assertEqual(data['sync']['latest_run']['status'], 'failed')
        self.assertIsNone(data['sync']['last_success'])

    def test_uninitialized_and_corrupt_databases_are_unavailable(self):
        sqlite3.connect(self.database).close()
        self.assertEqual(self.get().status_code, 503)
        self.database.write_text('not a database')
        self.assertEqual(self.get().status_code, 503)

    def test_write_methods_are_not_allowed(self):
        self.assertEqual(self.client.post('/api/madison/reports').status_code, 405)
        self.assertFalse(self.database.exists())
