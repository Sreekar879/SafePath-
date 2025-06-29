from flask import Flask, request, jsonify
from flask_cors import CORS
import os
from datetime import datetime
import uuid
import sqlite3
import pandas as pd
import math
import requests
from functools import wraps, lru_cache
from jose import jwt
import threading
import random
from sklearn.cluster import DBSCAN
import numpy as np

app = Flask(__name__)
CORS(app, resources={r"/api/*": {"origins": "*"}})

# --- Crime Data Processor ---
class CrimeDataProcessor:
    def __init__(self, filepath):
        # Ensure the data directory and file exist
        if not os.path.exists(filepath):
            raise FileNotFoundError(f"Data file not found at {filepath}")
        self.df = pd.read_csv(filepath)
        # Convert timestamp column to datetime objects for later use
        self.df['timestamp'] = pd.to_datetime(self.df['timestamp'])

    def get_all_crimes(self):
        # Convert dataframe to a list of dictionaries
        return self.df.to_dict('records')

# --- Database Setup ---
def init_database():
    """Initializes the database and creates the 'reports' and 'push_tokens' tables if they don't exist."""
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS reports (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            description TEXT,
            type TEXT NOT NULL,
            latitude REAL NOT NULL,
            longitude REAL NOT NULL,
            user_id TEXT
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS push_tokens (
            user_id TEXT PRIMARY KEY,
            token TEXT NOT NULL
        )
    ''')
    conn.commit()
    conn.close()

# Initialize crime data processor
crime_processor = CrimeDataProcessor('data/crime_data.csv')

# --- API Endpoints ---

@app.route('/api/nearby-crimes', methods=['GET'])
def get_nearby_crimes():
    """
    Returns historical crime data.
    """
    try:
        all_crimes = crime_processor.get_all_crimes()
        # Handle date serialization for JSON
        for crime in all_crimes:
            if 'timestamp' in crime and isinstance(crime['timestamp'], datetime):
                crime['timestamp'] = crime['timestamp'].isoformat()
        return jsonify(all_crimes)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/reports', methods=['GET'])
def get_reports():
    """Fetches all reports from the database."""
    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row  # This allows accessing columns by name
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM reports')
    rows = cursor.fetchall()
    conn.close()

    # Convert rows to a list of dictionaries with a location object
    reports = [
        {
            "id": row['id'],
            "title": row['title'],
            "description": row['description'],
            "type": row['type'],
            "location": {
                "latitude": row['latitude'],
                "longitude": row['longitude']
            }
        }
        for row in rows
    ]
    return jsonify(reports)

AUTH0_DOMAIN = 'dev-i04mgjr07fcdcdqb.us.auth0.com'
API_AUDIENCE = 'gDRBSYkY5uv1sgi3B6fsfUYadeUKNJuO'
ALGORITHMS = ['RS256']

def get_token_auth_header():
    auth = request.headers.get('Authorization', None)
    if not auth:
        return None
    parts = auth.split()
    if parts[0].lower() != 'bearer':
        return None
    elif len(parts) == 1:
        return None
    elif len(parts) > 2:
        return None
    token = parts[1]
    return token

def requires_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = get_token_auth_header()
        if not token:
            return jsonify({"message": "Authorization header is expected"}), 401
        jsonurl = requests.get(f'https://{AUTH0_DOMAIN}/.well-known/jwks.json')
        jwks = jsonurl.json()
        unverified_header = jwt.get_unverified_header(token)
        rsa_key = {}
        for key in jwks['keys']:
            if key['kid'] == unverified_header['kid']:
                rsa_key = {
                    'kty': key['kty'],
                    'kid': key['kid'],
                    'use': key['use'],
                    'n': key['n'],
                    'e': key['e']
                }
        if rsa_key:
            try:
                payload = jwt.decode(
                    token,
                    rsa_key,
                    algorithms=ALGORITHMS,
                    audience=API_AUDIENCE,
                    issuer=f'https://{AUTH0_DOMAIN}/'
                )
            except Exception as e:
                return jsonify({"message": "Token is invalid", "error": str(e)}), 401
            return f(*args, **kwargs, user=payload)
        return jsonify({"message": "Unable to find appropriate key"}), 401
    return decorated

@app.route('/api/reports', methods=['POST'])
@requires_auth
def create_report(user):
    if not request.json:
        return jsonify({"error": "Invalid request: JSON required"}), 400

    data = request.json
    required_fields = ['title', 'type', 'latitude', 'longitude']
    if not all(field in data and data.get(field) is not None for field in required_fields):
        return jsonify({"error": f"Missing required fields: {required_fields}"}), 400

    report_id = str(uuid.uuid4())
    user_id = user['sub']

    try:
        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        cursor.execute(
            'INSERT INTO reports (id, title, description, type, latitude, longitude, user_id) VALUES (?, ?, ?, ?, ?, ?, ?)',
            (
                report_id,
                data['title'],
                data.get('description', ''),
                data['type'],
                data['latitude'],
                data['longitude'],
                user_id
            )
        )
        conn.commit()
        conn.close()
    except sqlite3.Error as e:
        print(f"Database error: {e}")
        return jsonify({"error": "A database error occurred"}), 500

    # Fetch the newly created report to return it
    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM reports WHERE id = ?", (report_id,))
    new_report = dict(cursor.fetchone())
    conn.close()

    return jsonify(new_report), 201

@app.route('/api/reports/<report_id>', methods=['DELETE'])
def delete_report(report_id):
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute('DELETE FROM reports WHERE id = ?', (report_id,))
    conn.commit()
    conn.close()
    return jsonify({'status': 'success', 'message': f'Report {report_id} deleted'})

def haversine(lat1, lon1, lat2, lon2):
    """Calculate the great-circle distance between two points on the Earth (in meters)."""
    R = 6371000  # Earth radius in meters
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c

@app.route('/api/safety-rating', methods=['GET'])
def get_safety_rating():
    try:
        lat = float(request.args.get('lat'))
        lon = float(request.args.get('lon'))
        now = datetime.now()
        one_year_ago = now.replace(year=now.year - 1)
        crimes = crime_processor.get_all_crimes()
        # Filter crimes within 500 meters and last year
        nearby_crimes = [
            crime for crime in crimes
            if (
                'latitude' in crime and 'longitude' in crime and 'timestamp' in crime and
                haversine(lat, lon, float(crime['latitude']), float(crime['longitude'])) <= 500 and
                pd.to_datetime(crime['timestamp']) >= one_year_ago
            )
        ]
        count = len(nearby_crimes)
        if count <= 2:
            rating = 'safe'
        elif count <= 5:
            rating = 'caution'
        else:
            rating = 'danger'
        return jsonify({
            'status': 'success',
            'rating': rating,
            'score': count,
            'timestamp': now.isoformat()
        })
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 400

def find_danger_zones(crimes, min_crimes=3, radius_m=200):
    zones = []
    visited = set()
    for i, crime in enumerate(crimes):
        if i in visited:
            continue
        lat1 = float(crime['latitude'])
        lon1 = float(crime['longitude'])
        # Find all crimes within radius_m of this crime
        cluster = [i]
        for j, other in enumerate(crimes):
            if j == i or j in visited:
                continue
            lat2 = float(other['latitude'])
            lon2 = float(other['longitude'])
            if haversine(lat1, lon1, lat2, lon2) <= radius_m:
                cluster.append(j)
        if len(cluster) >= min_crimes:
            # Mark all in this cluster as visited
            visited.update(cluster)
            zones.append({
                'id': i,
                'location': {'latitude': lat1, 'longitude': lon1},
                'radius': radius_m,
                'strokeColor': 'rgba(255,0,0,0.5)',
                'fillColor': 'rgba(255,0,0,0.2)',
                'description': f"{len(cluster)} incidents nearby"
            })
    return zones

CRIMEOMETER_API_KEY = "Re8JABNyH9azjNR5iTTpUyi3S9JEuRy9TC6iOdvd"
CRIMEOMETER_API_URL = "https://api.crimeometer.com/v1/incidents/raw-data"

def fetch_crimeometer_incidents(lat, lon, radius_m=16090, days=90):
    # radius_m default is 10 miles (16090 meters)
    from datetime import datetime, timedelta
    now = datetime.utcnow()
    start = now - timedelta(days=days)
    params = {
        "lat": lat,
        "lon": lon,
        "distance": f"{int(radius_m/1609)}mi",  # convert meters to miles
        "datetime_ini": start.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "datetime_end": now.strftime("%Y-%m-%dT%H:%M:%S.000Z")
    }
    headers = {"x-api-key": CRIMEOMETER_API_KEY}
    response = requests.get(CRIMEOMETER_API_URL, headers=headers, params=params)
    print("Crimeometer API status code:", response.status_code)
    data = response.json()
    print("Crimeometer API response:", data)
    # Return a list of dicts with latitude and longitude
    return [
        {
            "latitude": inc["incident_latitude"],
            "longitude": inc["incident_longitude"]
        }
        for inc in data.get("incidents", [])
        if inc.get("incident_latitude") and inc.get("incident_longitude")
    ]

@app.route('/api/danger-zones', methods=['GET'])
def get_danger_zones():
    try:
        lat = request.args.get('lat', type=float)
        lon = request.args.get('lon', type=float)
        if lat is None or lon is None:
            return jsonify([])
        # Fetch live incidents (or sample data)
        live_incidents = fetch_crimeometer_incidents(lat, lon)
        print(f"Fetched {len(live_incidents)} live incidents from Crimeometer")
        # Optionally, add user reports as before
        conn = sqlite3.connect('database.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM reports')
        rows = cursor.fetchall()
        conn.close()
        user_reports = [
            {
                'latitude': row['latitude'],
                'longitude': row['longitude'],
            }
            for row in rows
        ]
        all_incidents = live_incidents + user_reports
        # --- DBSCAN clustering ---
        if len(all_incidents) < 2:
            return jsonify([])
        coords = np.array([[inc['latitude'], inc['longitude']] for inc in all_incidents])
        # DBSCAN params: eps in degrees (~200m), min_samples=3
        db = DBSCAN(eps=0.002, min_samples=3).fit(coords)
        labels = db.labels_
        clusters = []
        for cluster_id in set(labels):
            if cluster_id == -1:
                continue  # noise
            cluster_points = coords[labels == cluster_id]
            center_lat = float(np.mean(cluster_points[:, 0]))
            center_lon = float(np.mean(cluster_points[:, 1]))
            clusters.append({
                'id': int(cluster_id),
                'location': {'latitude': center_lat, 'longitude': center_lon},
                'radius': 200,  # meters (for frontend circle)
                'strokeColor': 'rgba(255,0,0,0.5)',
                'fillColor': 'rgba(255,0,0,0.2)',
                'description': f"{len(cluster_points)} incidents nearby (DBSCAN)"
            })
        return jsonify(clusters)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/clear-reports', methods=['POST'])
def clear_reports():
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute('DELETE FROM reports')
    conn.commit()
    conn.close()
    return jsonify({'status': 'success', 'message': 'All reports deleted'})

# Simple in-memory cache for live crimes
live_crimes_cache = {}
live_crimes_cache_lock = threading.Lock()

@app.route('/api/live-crimes', methods=['GET'])
def get_live_crimes():
    """
    Returns recent individual crime incidents from Crimeometer for a given lat/lon.
    Query params: lat, lon, radius_m (optional, default 16090), days (optional, default 30)
    """
    try:
        lat = request.args.get('lat', type=float)
        lon = request.args.get('lon', type=float)
        radius_m = request.args.get('radius_m', default=16090, type=int)
        days = request.args.get('days', default=30, type=int)
        if lat is None or lon is None:
            return jsonify({'error': 'lat and lon are required'}), 400
        cache_key = f"{lat:.4f},{lon:.4f},{radius_m},{days}"
        # Fetch incidents from Crimeometer
        from datetime import datetime, timedelta
        now = datetime.utcnow()
        start = now - timedelta(days=days)
        params = {
            "lat": lat,
            "lon": lon,
            "distance": f"{int(radius_m/1609)}mi",
            "datetime_ini": start.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            "datetime_end": now.strftime("%Y-%m-%dT%H:%M:%S.000Z")
        }
        headers = {"x-api-key": CRIMEOMETER_API_KEY}
        response = requests.get(CRIMEOMETER_API_URL, headers=headers, params=params)
        if response.status_code == 429:
            # Rate limit exceeded, serve cached/sample data
            with live_crimes_cache_lock:
                if cache_key in live_crimes_cache:
                    print("Serving cached live crimes for:", cache_key)
                    return jsonify(live_crimes_cache[cache_key])
                # If no cache, serve static sample for Chicago
                if abs(lat - 41.8781) < 0.1 and abs(lon + 87.6298) < 0.1:
                    print("Serving static sample data for Chicago")
                    # Expanded sample: 50+ points across Chicago
                    sample = [
                        {"latitude": 41.8781, "longitude": -87.6298, "type": "theft", "severity": "property-crime", "timestamp": "2024-05-01T12:00:00Z"},
                        {"latitude": 41.881, "longitude": -87.63, "type": "assault", "severity": "violent-crime", "timestamp": "2024-05-01T13:00:00Z"},
                        {"latitude": 41.88, "longitude": -87.62, "type": "burglary", "severity": "property-crime", "timestamp": "2024-05-01T14:00:00Z"},
                        {"latitude": 41.879, "longitude": -87.628, "type": "robbery", "severity": "violent-crime", "timestamp": "2024-05-01T15:00:00Z"},
                        {"latitude": 41.877, "longitude": -87.631, "type": "vandalism", "severity": "property-crime", "timestamp": "2024-05-01T16:00:00Z"},
                    ]
                    # Add 45 more points spread across Chicago
                    for i in range(45):
                        sample.append({
                            "latitude": round(random.uniform(41.75, 42.02), 5),
                            "longitude": round(random.uniform(-87.85, -87.55), 5),
                            "type": random.choice(["theft", "assault", "burglary", "robbery", "vandalism", "arson", "fraud", "drugs"]),
                            "severity": random.choice(["property-crime", "violent-crime", "other"]),
                            "timestamp": f"2024-05-01T{random.randint(0,23):02d}:00:00Z"
                        })
                    return jsonify(sample)
                print("No cache/sample data available for:", cache_key)
                return jsonify([])
        data = response.json()
        # Return a list of dicts with lat, lon, type, severity, timestamp
        crimes = []
        for inc in data.get("incidents", []):
            if inc.get("incident_latitude") and inc.get("incident_longitude"):
                crimes.append({
                    "latitude": inc["incident_latitude"],
                    "longitude": inc["incident_longitude"],
                    "type": inc.get("incident_offense"),
                    "severity": inc.get("incident_offense_category"),
                    "timestamp": inc.get("incident_date"),
                })
        # Cache the result
        with live_crimes_cache_lock:
            live_crimes_cache[cache_key] = crimes
        return jsonify(crimes)
    except Exception as e:
        # On error, try to serve cache/sample
        cache_key = f"{lat:.4f},{lon:.4f},{radius_m},{days}"
        with live_crimes_cache_lock:
            if cache_key in live_crimes_cache:
                print("Serving cached live crimes for:", cache_key)
                return jsonify(live_crimes_cache[cache_key])
            if abs(lat - 41.8781) < 0.1 and abs(lon + 87.6298) < 0.1:
                print("Serving static sample data for Chicago (error fallback)")
                # Expanded sample: 50+ points across Chicago
                sample = [
                    {"latitude": 41.8781, "longitude": -87.6298, "type": "theft", "severity": "property-crime", "timestamp": "2024-05-01T12:00:00Z"},
                    {"latitude": 41.881, "longitude": -87.63, "type": "assault", "severity": "violent-crime", "timestamp": "2024-05-01T13:00:00Z"},
                    {"latitude": 41.88, "longitude": -87.62, "type": "burglary", "severity": "property-crime", "timestamp": "2024-05-01T14:00:00Z"},
                    {"latitude": 41.879, "longitude": -87.628, "type": "robbery", "severity": "violent-crime", "timestamp": "2024-05-01T15:00:00Z"},
                    {"latitude": 41.877, "longitude": -87.631, "type": "vandalism", "severity": "property-crime", "timestamp": "2024-05-01T16:00:00Z"},
                ]
                # Add 45 more points spread across Chicago
                for i in range(45):
                    sample.append({
                        "latitude": round(random.uniform(41.75, 42.02), 5),
                        "longitude": round(random.uniform(-87.85, -87.55), 5),
                        "type": random.choice(["theft", "assault", "burglary", "robbery", "vandalism", "arson", "fraud", "drugs"]),
                        "severity": random.choice(["property-crime", "violent-crime", "other"]),
                        "timestamp": f"2024-05-01T{random.randint(0,23):02d}:00:00Z"
                    })
                return jsonify(sample)
        print("No cache/sample data available for:", cache_key)
        return jsonify([])

@app.route('/api/push-token', methods=['POST'])
@requires_auth
def save_push_token(user):
    if not request.json or 'token' not in request.json:
        return jsonify({'error': 'Token required'}), 400
    user_id = user['sub']
    token = request.json['token']
    try:
        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        # Upsert logic: replace if exists
        cursor.execute('''
            INSERT INTO push_tokens (user_id, token) VALUES (?, ?)
            ON CONFLICT(user_id) DO UPDATE SET token=excluded.token
        ''', (user_id, token))
        conn.commit()
        conn.close()
        return jsonify({'status': 'success'}), 200
    except Exception as e:
        print('Error saving push token:', e)
        return jsonify({'error': 'Database error'}), 500

if __name__ == '__main__':
    # Create data directory if it doesn't exist to avoid errors on first run
    os.makedirs('data', exist_ok=True)
    
    init_database() # Initialize the database on startup
    
    # Start the Flask application
    app.run(host='0.0.0.0', port=5001, debug=True) 