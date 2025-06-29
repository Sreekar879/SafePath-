import pandas as pd
import numpy as np
from datetime import datetime
from geopy.distance import geodesic
from sklearn.preprocessing import StandardScaler

class CrimeDataProcessor:
    def __init__(self, data_path):
        """Initialize the crime data processor with a path to the crime data CSV."""
        try:
            self.df = pd.read_csv(data_path)
            # Ensure required columns exist
            required_columns = ['latitude', 'longitude', 'timestamp', 'crime_type', 'severity']
            if not all(col in self.df.columns for col in required_columns):
                # If file doesn't exist or is invalid, create sample data
                self._create_sample_data()
        except FileNotFoundError:
            self._create_sample_data()
        
        # Convert timestamp to datetime
        self.df['timestamp'] = pd.to_datetime(self.df['timestamp'])
        
        # Initialize severity weights
        self.severity_weights = {
            'low': 1,
            'medium': 2,
            'high': 3
        }

    def _create_sample_data(self):
        """Create sample crime data for testing."""
        # Generate random coordinates around a center point (e.g., San Francisco)
        center_lat, center_lon = 37.7749, -122.4194
        n_samples = 1000
        
        # Generate random coordinates within ~5km of center
        lat_variation = 0.045  # ~5km
        lon_variation = 0.045
        
        self.df = pd.DataFrame({
            'latitude': np.random.normal(center_lat, lat_variation, n_samples),
            'longitude': np.random.normal(center_lon, lon_variation, n_samples),
            'timestamp': pd.date_range(
                start=datetime.now() - pd.Timedelta(days=30),
                periods=n_samples,
                freq='H'
            ),
            'crime_type': np.random.choice(
                ['theft', 'assault', 'vandalism', 'burglary', 'other'],
                n_samples
            ),
            'severity': np.random.choice(
                ['low', 'medium', 'high'],
                n_samples,
                p=[0.6, 0.3, 0.1]
            )
        })
        
        # Save sample data
        self.df.to_csv('data/crime_data.csv', index=False)

    def get_crimes_in_radius(self, lat, lon, radius_km, time_threshold):
        """Get crimes within specified radius and time threshold."""
        # Filter by time
        recent_crimes = self.df[self.df['timestamp'] >= time_threshold]
        
        # Calculate distances and filter by radius
        crimes_in_radius = []
        for _, crime in recent_crimes.iterrows():
            distance = geodesic(
                (lat, lon),
                (crime['latitude'], crime['longitude'])
            ).kilometers
            
            if distance <= radius_km:
                crime_dict = crime.to_dict()
                crime_dict['distance'] = round(distance, 2)
                crimes_in_radius.append(crime_dict)
        
        return crimes_in_radius

class SafetyScorer:
    def __init__(self, crime_processor):
        """Initialize the safety scorer with a crime data processor."""
        self.crime_processor = crime_processor
        self.scaler = StandardScaler()
        
        # Define thresholds for safety ratings
        self.thresholds = {
            'Safe': 0.3,    # Below this score is considered safe
            'Caution': 0.7  # Between Safe and Danger thresholds
        }

    def get_safety_rating(self, lat, lon):
        """Calculate safety rating for a given location."""
        # Get crimes within 1km radius
        crimes = self.crime_processor.get_crimes_in_radius(
            lat, lon,
            radius_km=1.0,
            time_threshold=datetime.now() - pd.Timedelta(days=30)
        )
        
        if not crimes:
            return 'Safe', 0.0
        
        # Calculate weighted crime score
        total_score = 0
        for crime in crimes:
            severity_weight = self.crime_processor.severity_weights[crime['severity']]
            # Weight by recency (more recent crimes have higher weight)
            recency_weight = 1.0
            if 'timestamp' in crime:
                days_old = (datetime.now() - pd.to_datetime(crime['timestamp'])).days
                recency_weight = max(0.1, 1 - (days_old / 30))
            
            # Weight by distance (closer crimes have higher weight)
            distance_weight = 1 - (crime['distance'] / 1.0)  # 1.0 is max radius
            
            crime_score = severity_weight * recency_weight * distance_weight
            total_score += crime_score
        
        # Normalize score between 0 and 1
        normalized_score = min(1.0, total_score / 10.0)  # Arbitrary scaling factor
        
        # Determine safety rating
        if normalized_score <= self.thresholds['Safe']:
            rating = 'Safe'
        elif normalized_score <= self.thresholds['Caution']:
            rating = 'Caution'
        else:
            rating = 'Danger'
        
        return rating, round(normalized_score, 2) 