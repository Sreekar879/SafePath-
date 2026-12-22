import sqlite3
import tempfile
import unittest
from pathlib import Path

from madison_storage import save_snapshot

REPORT = {
    'source': 'madison_police',
    'source_id': '/police/incident-reports/2026-12-01/example',
    'source_url': 'https://www.cityofmadison.com/police/incident-reports/2026-12-01/example',
    'title': "Example's report",
    'occurred_at': '2026-12-01T18:30:00Z',
    'updated_date': None,
    'address': None,
}


def snapshot(*reports, retrieved='2026-12-02T12:00:00Z'):
    return {'retrieved_at': retrieved, 'reports': list(reports)}


class MadisonStorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.database = Path(self.temp.name) / 'reports.sqlite3'

    def rows(self):
        connection = sqlite3.connect(self.database)
        connection.row_factory = sqlite3.Row
        try:
            return [dict(row) for row in connection.execute('SELECT * FROM madison_reports')]
        finally:
            connection.close()

    def test_repeated_import_and_duplicates_create_one_persistent_row(self):
        batch = snapshot(REPORT, REPORT)
        self.assertEqual(save_snapshot(self.database, batch), 1)
        save_snapshot(self.database, batch)
        rows = self.rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['title'], "Example's report")
        self.assertIsNone(rows[0]['address'])
        self.assertEqual(rows[0]['source_url'], REPORT['source_url'])

    def test_new_snapshot_updates_details_and_preserves_first_seen(self):
        save_snapshot(self.database, snapshot(REPORT))
        original = self.rows()[0]
        updated = {**REPORT, 'title': 'Corrected title', 'address': '100 block Example St',
                   'updated_date': '2026-12-03'}
        save_snapshot(self.database, snapshot(updated, retrieved='2026-12-03T12:00:00Z'))
        row = self.rows()[0]
        self.assertEqual(row['title'], 'Corrected title')
        self.assertEqual(row['address'], updated['address'])
        self.assertEqual(row['updated_date'], '2026-12-03')
        self.assertEqual(row['first_seen_at'], original['first_seen_at'])
        self.assertGreater(row['last_seen_at'], original['last_seen_at'])

    def test_old_snapshot_cannot_overwrite_newer_details(self):
        updated = {**REPORT, 'title': 'New details'}
        save_snapshot(self.database, snapshot(updated, retrieved='2026-12-03T12:00:00Z'))
        save_snapshot(self.database, snapshot(REPORT))
        self.assertEqual(self.rows()[0]['title'], 'New details')

    def test_equivalent_timezone_replay_does_not_change_row(self):
        save_snapshot(self.database, snapshot(REPORT))
        before = self.rows()
        save_snapshot(self.database, snapshot(REPORT, retrieved='2026-12-02T06:00:00-06:00'))
        self.assertEqual(self.rows(), before)

    def test_absent_reports_are_retained_and_other_tables_untouched(self):
        with sqlite3.connect(self.database) as connection:
            connection.execute('CREATE TABLE reports (title TEXT)')
            connection.execute("INSERT INTO reports VALUES ('Community report')")
        save_snapshot(self.database, snapshot(REPORT))
        other = {**REPORT, 'source_id': REPORT['source_id'] + '-other'}
        save_snapshot(self.database, snapshot(other))
        save_snapshot(self.database, snapshot())
        self.assertEqual(len(self.rows()), 2)
        with sqlite3.connect(self.database) as connection:
            self.assertEqual(connection.execute('SELECT title FROM reports').fetchone()[0], 'Community report')

    def test_failed_batch_rolls_back_prior_inserts_and_updates(self):
        save_snapshot(self.database, snapshot(REPORT))
        before = self.rows()
        changed = {**REPORT, 'title': 'Must roll back'}
        new = {**REPORT, 'source_id': 'new'}
        invalid = {**REPORT, 'source_id': 'invalid', 'title': None}
        with self.assertRaises(sqlite3.IntegrityError):
            save_snapshot(self.database, snapshot(changed, new, invalid, retrieved='2026-12-04T12:00:00Z'))
        self.assertEqual(self.rows(), before)

    def test_naive_retrieval_timestamp_is_rejected_before_writing(self):
        with self.assertRaises(ValueError):
            save_snapshot(self.database, snapshot(REPORT, retrieved='2026-12-02T12:00:00'))
        self.assertFalse(self.database.exists())
