"""Validated incident queries. Provider errors never become synthetic incidents."""

import csv
import math
import os
from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from pathlib import Path

import requests
from flask import Blueprint, jsonify, request

UTC = timezone.utc
PROVIDER_URL = "https://api.crimeometer.com/v1/incidents/raw-data"
LOCAL_DATA = Path(__file__).parent / "data" / "crime_data.csv"
incidents_api = Blueprint("incidents", __name__)


def iso(value):
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def timestamp(value):
    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    return parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed.astimezone(UTC)


def number(value, name, minimum, maximum):
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number.") from None
    if not math.isfinite(parsed) or not minimum <= parsed <= maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}.")
    return parsed


@dataclass(frozen=True)
class IncidentQuery:
    lat: float
    lon: float
    radius_m: float
    start: datetime
    end: datetime
    source: str = "crimeometer"

    @classmethod
    def parse(cls, args, now=None):
        now = now or datetime.now(UTC)
        lat = number(args.get("lat"), "lat", -90, 90)
        lon = number(args.get("lon"), "lon", -180, 180)
        radius = number(args.get("radius_m", args.get("radius", 5000)), "radius_m", 100, 50000)
        source = args.get("source", "crimeometer")
        if source not in ("crimeometer", "local"):
            raise ValueError("source must be crimeometer or local.")
        start_date, end_date = args.get("start_date"), args.get("end_date")
        if start_date is not None or end_date is not None:
            if not start_date or not end_date:
                raise ValueError("Provide both start_date and end_date (YYYY-MM-DD).")
            if "days" in args:
                raise ValueError("Use days or a date range, not both.")
            try:
                start_day = datetime.strptime(start_date, "%Y-%m-%d").date()
                end_day = datetime.strptime(end_date, "%Y-%m-%d").date()
            except ValueError:
                raise ValueError("Dates must use YYYY-MM-DD.") from None
            if start_day > end_day or end_day > now.date():
                raise ValueError("Dates must be ordered and cannot be in the future.")
            start = datetime.combine(start_day, time.min, UTC)
            end = min(datetime.combine(end_day, time.max, UTC), now)
            if end - start > timedelta(days=366):
                raise ValueError("The date range cannot exceed 366 days.")
        else:
            days = number(args.get("days", 30), "days", 1, 365)
            if not days.is_integer():
                raise ValueError("days must be a whole number.")
            start, end = now - timedelta(days=days), now
        return cls(lat, lon, radius, start, end, source)

    def as_dict(self):
        return {"lat": self.lat, "lon": self.lon, "radius_m": self.radius_m,
                "start_date": iso(self.start), "end_date": iso(self.end)}


def distance_m(lat1, lon1, lat2, lon2):
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi, dlambda = phi2 - phi1, math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 6371000 * 2 * math.asin(math.sqrt(min(1, max(0, a))))


def filter_incidents(records, query, provider=False):
    """Normalize records and enforce exact radius/time limits after retrieval."""
    result, rejected = [], 0
    for index, row in enumerate(records):
        try:
            lat = number(row.get("incident_latitude" if provider else "latitude"), "latitude", -90, 90)
            lon = number(row.get("incident_longitude" if provider else "longitude"), "longitude", -180, 180)
            occurred = timestamp(row.get("incident_date" if provider else "timestamp"))
            distance = distance_m(query.lat, query.lon, lat, lon)
        except (AttributeError, TypeError, ValueError, OverflowError):
            rejected += 1
            continue
        if distance > query.radius_m or not query.start <= occurred <= query.end:
            continue
        result.append({
            "id": str(row.get("incident_code") or row.get("id") or f"{query.source}-{index}"),
            "latitude": lat, "longitude": lon, "timestamp": iso(occurred),
            "type": row.get("incident_offense" if provider else "crime_type") or "Unspecified incident",
            "source": row.get("incident_source_name") or ("CrimeoMeter" if provider else "Local dataset (unverified)"),
            "distance_m": round(distance, 1),
        })
    result.sort(key=lambda item: timestamp(item["timestamp"]), reverse=True)
    return result, rejected


def query_incidents(query, *, get=None, now=None, local_path=None):
    now = now or datetime.now(UTC)
    result = {
        "status": "unavailable", "incidents": [], "query": query.as_dict(),
        "source": {"id": query.source, "name": "CrimeoMeter" if query.source == "crimeometer" else "Local dataset (unverified)"},
        "retrieved_at": None, "latest_incident_at": None,
        "coverage": "unknown", "complete": False,
        "message": "Incident data is unavailable. This does not indicate that the area is safe.",
    }
    if query.source == "local":
        try:
            with Path(local_path or LOCAL_DATA).open(newline="") as handle:
                reader = csv.DictReader(handle)
                if not {"latitude", "longitude", "timestamp"}.issubset(reader.fieldnames or []):
                    result["reason"] = "invalid_local_data"
                    return result, 503
                records = list(reader)
        except (OSError, UnicodeError, csv.Error):
            result["reason"] = "local_data_unavailable"
            return result, 503
        complete = True
        result["coverage"] = "unverified_local_dataset"
    else:
        api_key = os.getenv("CRIMEOMETER_API_KEY", "").strip()
        if not api_key:
            result["reason"] = "provider_not_configured"
            return result, 503
        try:
            # Round UP to avoid shrinking the provider radius; exact filtering follows.
            miles = math.ceil(query.radius_m / 1609.344 * 1000000) / 1000000
            response = (get or requests.get)(
                PROVIDER_URL,
                headers={"x-api-key": api_key},
                params={"lat": query.lat, "lon": query.lon, "distance": f"{miles:.6f}mi",
                        "datetime_ini": iso(query.start), "datetime_end": iso(query.end), "page": 1},
                timeout=(3.05, 10),
            )
            if response.status_code != 200:
                result["reason"] = "provider_rate_limited" if response.status_code == 429 else "provider_error"
                return result, 503
            data = response.json()
            if not isinstance(data, dict) or not isinstance(data.get("incidents"), list):
                raise ValueError("Invalid provider payload")
            records = data["incidents"]
            # Fetch one page only; never present it as a complete result if more exist
            # or if the provider does not expose pagination metadata.
            pages = data.get("total_pages", data.get("pages_count"))
            total = data.get("total_incidents", data.get("incidents_count"))
            complete = (pages is not None and int(pages) <= 1
                        and total is not None and int(total) <= len(records))
        except (requests.RequestException, ValueError, TypeError, OverflowError):
            result["reason"] = "provider_unavailable"
            return result, 503
    incidents, rejected = filter_incidents(records, query, provider=query.source == "crimeometer")
    complete = complete and rejected == 0
    result.update({"status": "ok" if complete else "partial", "incidents": incidents,
                   "retrieved_at": iso(now), "complete": complete,
                   "latest_incident_at": incidents[0]["timestamp"] if incidents else None,
                   "rejected_records": rejected})
    if query.source == "local":
        result["message"] = "Local file only; provenance and geographic coverage are unverified. Not live data."
    elif not complete:
        result["message"] = "Partial results: the provider may have more records, or some records could not be validated."
    elif not incidents:
        result["message"] = "No matching incidents were returned. Coverage is unknown; this does not establish safety."
    else:
        result["message"] = "Reported incidents only. Coverage and reporting delays vary; this is not a safety rating."
    return result, 200


@incidents_api.route("/api/incidents")
@incidents_api.route("/api/nearby-crimes")
@incidents_api.route("/api/live-crimes")
def get_incidents():
    try:
        query = IncidentQuery.parse(request.args)
    except ValueError as error:
        return jsonify({"status": "invalid_query", "message": str(error), "incidents": []}), 400
    result, status = query_incidents(query)
    return jsonify(result), status
