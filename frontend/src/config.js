// API Configuration
export const API_URL = process.env.EXPO_PUBLIC_API_URL || 'http://localhost:5001';

// Map Configuration
export const MAP_CONFIG = {
  initialRegion: {
    latitude: 37.7749,  // Default to San Francisco
    longitude: -122.4194,
    latitudeDelta: 0.0922,
    longitudeDelta: 0.0421,
  },
  dangerZoneColors: {
    stroke: 'rgba(255, 0, 0, 0.5)',
    fill: 'rgba(255, 0, 0, 0.2)',
  },
  markerColors: {
    danger: 'red',
    warning: 'orange',
  },
};

// Other configuration settings can be added here
export const APP_CONFIG = {
  name: 'SafePath',
  version: '1.0.0',
  environment: process.env.NODE_ENV || 'development',
}; 