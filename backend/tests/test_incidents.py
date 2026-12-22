import csv
import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock, patch

import requests
from flask import Flask

from incidents import IncidentQuery, filter_incidents, incidents_api, query_incidents

NOW = datetime(2026, 12, 22, 12, tzinfo=timezone.utc)


def query(**kwargs):
    return IncidentQuery.parse({'lat': '0', 'lon': '0', 'radius_m': '1000', **kwargs}, now=NOW)


def record(lat=0, lon=0, date='2026-12-20T12:00:00Z', **kwargs):
    return {'latitude': lat, 'longitude': lon, 'timestamp': date, 'crime_type': 'theft', **kwargs}


def provider_record(lat=0, lon=0, date='2026-12-20T12:00:00Z'):
    return {'incident_latitude': lat, 'incident_longitude': lon, 'incident_date': date,
            'incident_offense': 'Theft', 'incident_code': 'test-1'}


class QueryTests(unittest.TestCase):
    def test_invalid_coordinates_and_bounds(self):
        for args in ({'lat': ''}, {'lat': 'nan'}, {'lat': 'inf'}, {'lat': 91}, {'lon': -181},
                     {'radius_m': 0}, {'radius_m': 50001}, {'days': '1.5'}, {'days': 366},
                     {'source': 'made-up'}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                query(**args)

    def test_invalid_dates(self):
        for args in ({'start_date': '2026-12-01'}, {'start_date': '', 'end_date': ''},
                     {'start_date': '2026-02-30', 'end_date': '2026-12-20'},
                     {'start_date': '2026-12-20', 'end_date': '2026-12-19'},
                     {'start_date': '2026-12-20', 'end_date': '2027-01-01'},
                     {'start_date': '2024-01-01', 'end_date': '2026-01-01'},
                     {'start_date': '2026-12-01', 'end_date': '2026-12-20', 'days': '5'}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                query(**args)

    def test_filter_distance_time_and_invalid_records(self):
        rows = [record(), record(lon=0.02), record(date='2026-10-01'),
                record(date='2026-12-23'), record(lat='nan'), {}]
        selected, rejected = filter_incidents(rows, query())
        self.assertEqual(len(selected), 1)
        self.assertEqual(rejected, 2)
        self.assertEqual(selected[0]['distance_m'], 0)

    def test_zero_coordinates_are_valid(self):
        selected, rejected = filter_incidents([provider_record()], query(), provider=True)
        self.assertEqual(len(selected), 1)
        self.assertEqual(rejected, 0)

    def test_calendar_end_date_and_timezone_boundaries(self):
        q = query(start_date='2026-12-20', end_date='2026-12-20')
        rows = [record(date='2026-12-20T00:00:00Z'), record(date='2026-12-20T23:59:59Z'),
                record(date='2026-12-21T00:30:00+01:00'), record(date='2026-12-21T00:00:00Z')]
        self.assertEqual(len(filter_incidents(rows, q)[0]), 3)

    def test_distance_across_date_line(self):
        q = query(lat=0, lon=179.999, radius_m=500)
        self.assertEqual(len(filter_incidents([record(lon=-179.999)], q)[0]), 1)


class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {'CRIMEOMETER_API_KEY': 'test-only-placeholder'})
        self.env.start()
        self.addCleanup(self.env.stop)

    def response(self, rows=None, **metadata):
        rows = [] if rows is None else rows
        return Mock(status_code=200, json=Mock(return_value={
            'incidents': rows, 'total_pages': 1, 'total_incidents': len(rows), **metadata}))

    def test_missing_key_never_calls_provider(self):
        with patch.dict(os.environ, {'CRIMEOMETER_API_KEY': ''}):
            get = Mock()
            result, status = query_incidents(query(), get=get, now=NOW)
            self.assertEqual(status, 503)
            self.assertEqual(result['incidents'], [])
            self.assertEqual(result['reason'], 'provider_not_configured')
            get.assert_not_called()

    def test_provider_parameters_and_exact_filtering(self):
        get = Mock(return_value=self.response([provider_record(), provider_record(lon=1)]))
        result, status = query_incidents(query(radius_m=100), get=get, now=NOW)
        self.assertEqual(status, 200)
        self.assertEqual(len(result['incidents']), 1)
        params = get.call_args.kwargs['params']
        self.assertEqual(params['lat'], 0)
        self.assertGreaterEqual(float(params['distance'][:-2]) * 1609.344, 100)
        self.assertIn('timeout', get.call_args.kwargs)
        self.assertEqual(result['retrieved_at'], '2026-12-22T12:00:00Z')

    def test_empty_response_is_not_unavailable_or_safe(self):
        result, status = query_incidents(query(), get=Mock(return_value=self.response()), now=NOW)
        self.assertEqual(status, 200)
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(result['incidents'], [])
        self.assertEqual(result['coverage'], 'unknown')
        self.assertIn('does not establish safety', result['message'])

    def test_provider_failures_never_become_empty_success_or_fake_data(self):
        for get in (Mock(side_effect=requests.Timeout()), Mock(side_effect=requests.ConnectionError()),
                    Mock(return_value=Mock(status_code=429)), Mock(return_value=Mock(status_code=401)),
                    Mock(return_value=Mock(status_code=500)),
                    Mock(return_value=Mock(status_code=200, json=Mock(side_effect=ValueError()))),
                    Mock(return_value=Mock(status_code=200, json=Mock(return_value={})))):
            with self.subTest(get=get):
                result, status = query_incidents(query(), get=get, now=NOW)
                self.assertEqual(status, 503)
                self.assertEqual(result['status'], 'unavailable')
                self.assertEqual(result['incidents'], [])
                self.assertIsNone(result['retrieved_at'])

    def test_partial_pages_and_malformed_rows_are_disclosed(self):
        for response in (self.response([provider_record()], total_pages=3, total_incidents=30),
                         self.response([{'broken': True}]),
                         Mock(status_code=200, json=Mock(return_value={'incidents': []}))):
            result, status = query_incidents(query(), get=Mock(return_value=response), now=NOW)
            self.assertEqual(status, 200)
            self.assertEqual(result['status'], 'partial')
            self.assertFalse(result['complete'])

    def test_local_dataset_requires_explicit_selection_and_is_labeled(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'incidents.csv'
            with path.open('w', newline='') as handle:
                writer = csv.DictWriter(handle, fieldnames=list(record()))
                writer.writeheader()
                writer.writerows([record(), record(lon=1)])
            get = Mock()
            result, status = query_incidents(query(source='local'), local_path=path, get=get, now=NOW)
            self.assertEqual(status, 200)
            self.assertEqual(len(result['incidents']), 1)
            self.assertEqual(result['coverage'], 'unverified_local_dataset')
            self.assertIn('Not live data', result['message'])
            get.assert_not_called()


class RouteTests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.register_blueprint(incidents_api)
        self.client = app.test_client()

    def test_all_route_aliases_validate_coordinates(self):
        for path in ('/api/incidents', '/api/nearby-crimes', '/api/live-crimes'):
            response = self.client.get(path, query_string={'lat': 'nan', 'lon': '0'})
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.json['status'], 'invalid_query')

    def test_unconfigured_source_returns_structured_503(self):
        with patch.dict(os.environ, {'CRIMEOMETER_API_KEY': ''}):
            response = self.client.get('/api/incidents?lat=0&lon=0')
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json['status'], 'unavailable')


if __name__ == '__main__':
    unittest.main()
