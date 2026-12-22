"""Fetch one public MPD listing page; no database writes or geocoding."""

import json
import sys
from datetime import datetime, timezone
from urllib.parse import urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

LISTING_URL = "https://www.cityofmadison.com/police/incident-reports"


class MadisonSourceError(RuntimeError):
    """The source is unavailable or no longer matches the expected structure."""


def parse_listing(html):
    soup = BeautifulSoup(html, "html.parser")
    heading = soup.select_one("th#view-title-table-column")
    table = heading.find_parent("table") if heading else None
    rows = table.select("tbody tr") if table else []
    if not rows:
        raise MadisonSourceError("Madison report table is missing or empty; verify the source.")
    reports, seen = [], set()
    for row in rows:
        try:
            link = row.select_one("td.views-field-title a[href]")
            date_cell = row.select_one("td.views-field-field-incident-date")
            address = row.select_one("td.views-field-field-address-anon-address-line1")
            source_url = urljoin(LISTING_URL, link["href"])
            url = urlsplit(source_url)
            if (url.scheme != "https" or url.netloc != "www.cityofmadison.com"
                    or not url.path.startswith("/police/incident-reports/")
                    or url.query or url.fragment):
                raise ValueError("Unexpected report link")
            title = link.get_text(" ", strip=True)
            occurred = datetime.fromisoformat(date_cell.select_one("time")["datetime"].replace("Z", "+00:00"))
            if not title or occurred.tzinfo is None or address is None:
                raise ValueError("Missing required report field")
            updated = date_cell.select_one("small")
            updated_date = None
            if updated:
                value = updated.get_text(" ", strip=True).removeprefix("updated").strip()
                updated_date = datetime.strptime(value, "%m/%d/%Y").date().isoformat()
            report = {
                "source": "madison_police",
                "source_id": url.path,
                "source_url": source_url,
                "title": title,
                "occurred_at": occurred.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
                "updated_date": updated_date,
                "address": address.get_text(" ", strip=True) or None,
            }
        except (AttributeError, KeyError, TypeError, ValueError) as exc:
            raise MadisonSourceError("Malformed Madison report row; verify the source.") from exc
        if report["source_id"] not in seen:
            reports.append(report)
            seen.add(report["source_id"])
    return reports


def fetch_reports():
    try:
        response = requests.get(
            LISTING_URL, timeout=(3.05, 15), allow_redirects=False,
            headers={"User-Agent": "SafePath/0.1 (public Madison report reader)"},
        )
        response.raise_for_status()
        if response.status_code != 200 or "text/html" not in response.headers.get("Content-Type", "").lower():
            raise MadisonSourceError("Madison returned an unexpected response.")
        reports = parse_listing(response.text)
    except requests.RequestException as exc:
        raise MadisonSourceError("Could not retrieve Madison's published reports.") from exc
    return {
        "source_url": LISTING_URL,
        "retrieved_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "coverage": "One listing page of selected published reports; not live or comprehensive.",
        "reports": reports,
    }


if __name__ == "__main__":
    try:
        print(json.dumps(fetch_reports(), indent=2))
    except MadisonSourceError as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
