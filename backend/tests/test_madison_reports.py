"""Synthetic fixtures mirror MPD's listing structure, without personal data."""
import unittest
from unittest.mock import Mock, patch

import requests
from madison_reports import MadisonSourceError, fetch_reports, parse_listing

ROW = '''<tr>
<td class="views-field-title"><a href="/police/incident-reports/2026-12-01/example">Example &amp; report</a></td>
<td class="views-field-field-incident-date"><time datetime="2026-12-01T18:30:00Z">12/01/2026</time><small>updated 12/02/2026</small></td>
<td class="views-field-field-address-anon-address-line1">100 block Example St</td>
</tr>'''


def page(rows=ROW):
    return '<table><thead><tr><th id="view-title-table-column">Incident</th></tr></thead><tbody>' + rows + '</tbody></table>'


class MadisonReportsTests(unittest.TestCase):
    def test_normalizes_fields_and_preserves_source(self):
        report = parse_listing(page())[0]
        self.assertEqual(report['title'], 'Example & report')
        self.assertEqual(report['occurred_at'], '2026-12-01T18:30:00Z')
        self.assertEqual(report['updated_date'], '2026-12-02')
        self.assertEqual(report['address'], '100 block Example St')
        self.assertEqual(report['source_url'], 'https://www.cityofmadison.com/police/incident-reports/2026-12-01/example')

    def test_missing_address_and_update_are_allowed(self):
        report = parse_listing(page(ROW.replace('100 block Example St', '').replace('<small>updated 12/02/2026</small>', '')))[0]
        self.assertIsNone(report['address'])
        self.assertIsNone(report['updated_date'])

    def test_duplicate_links_are_collapsed(self):
        self.assertEqual(len(parse_listing(page(ROW * 2))), 1)

    def test_changed_page_or_bad_row_fails_explicitly(self):
        for html in ('<html>maintenance</html>', page(''), page(ROW.replace('2026-12-01T18:30:00Z', 'bad')), page(ROW.replace('2026-12-01T18:30:00Z', '2026-12-01T18:30:00')), page(ROW.replace('/police/incident-reports/2026-12-01/example', 'https://example.com/report'))):
            with self.subTest(html=html), self.assertRaises(MadisonSourceError):
                parse_listing(html)

    @patch('madison_reports.requests.get')
    def test_fetch_adds_retrieval_metadata(self, get):
        get.return_value = Mock(status_code=200, headers={'Content-Type': 'text/html; charset=UTF-8'}, text=page())
        result = fetch_reports()
        self.assertEqual(len(result['reports']), 1)
        self.assertIn('not live', result['coverage'])
        self.assertTrue(result['retrieved_at'].endswith('Z'))
        self.assertEqual(get.call_args.kwargs['timeout'], (3.05, 15))

    @patch('madison_reports.requests.get')
    def test_network_errors_are_not_empty_results(self, get):
        for error in (requests.Timeout(), requests.HTTPError()):
            get.side_effect = error
            with self.assertRaises(MadisonSourceError):
                fetch_reports()

    @patch('madison_reports.requests.get')
    def test_redirect_and_non_html_are_rejected(self, get):
        for status, content_type in ((302, 'text/html'), (200, 'application/json')):
            get.return_value = Mock(status_code=status, headers={'Content-Type': content_type})
            with self.assertRaises(MadisonSourceError):
                fetch_reports()
