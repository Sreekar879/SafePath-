import React, { useState, useEffect } from 'react';
import { View, StyleSheet, Alert, ActivityIndicator } from 'react-native';
import MapView, { Marker, Circle } from 'react-native-maps';
import * as Location from 'expo-location';
import * as Notifications from 'expo-notifications';
import { API_URL } from '../config';

export default function MapScreen() {
  // Hardcoded Chicago location for testing
  const chicagoLocation = {
    coords: {
      latitude: 41.8781,
      longitude: -87.6298,
    }
  };
  const [location, setLocation] = useState(chicagoLocation);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [dangerZones, setDangerZones] = useState([]);
  const [userReports, setUserReports] = useState([]);

  useEffect(() => {
    (async () => {
      // --- Push Notification Setup ---
      const { status: existingStatus } = await Notifications.getPermissionsAsync();
      let finalStatus = existingStatus;
      if (existingStatus !== 'granted') {
        const { status } = await Notifications.requestPermissionsAsync();
        finalStatus = status;
      }
      if (finalStatus !== 'granted') {
        console.log('Failed to get push token for push notification!');
      } else {
        const tokenData = await Notifications.getExpoPushTokenAsync();
        const expoPushToken = tokenData.data;
        console.log('Expo Push Token:', expoPushToken);
        // Send this token to your backend
        try {
          const res = await fetch(`${API_URL}/api/push-token`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ token: expoPushToken }),
          });
          if (res.ok) {
            console.log('Push token sent to backend successfully');
          } else {
            console.log('Failed to send push token to backend');
          }
        } catch (err) {
          console.log('Error sending push token to backend:', err);
        }
      }
      // --- End Push Notification Setup ---

      // Skip real location, use hardcoded Chicago
      setLocation(chicagoLocation);
      setLoading(false);
      // Fetch danger zones
      try {
        const response = await fetch(`${API_URL}/api/danger-zones?lat=41.8781&lon=-87.6298`);
        const data = await response.json();
        setDangerZones(data);
        // Fetch user reports
        const reportsResponse = await fetch(`${API_URL}/api/reports`);
        const reportsData = await reportsResponse.json();
        setUserReports(reportsData);
      } catch (err) {
        setError('Error loading map data');
        console.error(err);
      }
    })();
  }, []);

  const handleReportSubmit = async (reportData) => {
    try {
      const response = await fetch(`${API_URL}/api/reports`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          ...reportData,
          location: {
            latitude: location.coords.latitude,
            longitude: location.coords.longitude,
          },
        }),
      });

      if (!response.ok) {
        throw new Error('Failed to submit report');
      }

      const newReport = await response.json();
      setUserReports(prev => [...prev, newReport]);
      Alert.alert('Success', 'Report submitted successfully');
    } catch (err) {
      Alert.alert('Error', 'Failed to submit report');
      console.error(err);
    }
  };

  if (loading) {
    return (
      <View style={styles.loadingContainer}>
        <ActivityIndicator size="large" color="#0000ff" />
      </View>
    );
  }

  if (error) {
    return (
      <View style={styles.errorContainer}>
        <Text style={styles.errorText}>{error}</Text>
      </View>
    );
  }

  if (!location) {
    return (
      <View style={styles.errorContainer}>
        <Text style={styles.errorText}>Location not available</Text>
      </View>
    );
  }

  return (
    <View style={styles.container}>
      <MapView
        style={styles.map}
        initialRegion={{
          latitude: location.coords.latitude,
          longitude: location.coords.longitude,
          latitudeDelta: 0.0922,
          longitudeDelta: 0.0421,
        }}
        showsUserLocation={false}
        showsMyLocationButton={false}
      >
        {/* Red arrow marker for hardcoded location */}
        <Marker
          coordinate={{ latitude: 41.8781, longitude: -87.6298 }}
          title="Hardcoded Chicago Location"
          description="This is the simulated user location."
          pinColor="red"
          // Use a custom arrow icon if available, else default marker
        />

        {/* Danger Zones */}
        {dangerZones.map((zone) => (
          <Circle
            key={zone.id}
            center={{
              latitude: zone.location.latitude,
              longitude: zone.location.longitude,
            }}
            radius={zone.radius}
            strokeColor="rgba(255, 0, 0, 0.5)"
            fillColor="rgba(255, 0, 0, 0.2)"
          />
        ))}

        {/* User Reports */}
        {userReports.map((report) => (
          <Marker
            key={report.id}
            coordinate={{
              latitude: report.location.latitude,
              longitude: report.location.longitude,
            }}
            title={report.title}
            description={report.description}
            pinColor={report.type === 'danger' ? 'red' : 'orange'}
          />
        ))}
      </MapView>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
  },
  map: {
    width: '100%',
    height: '100%',
  },
  loadingContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
  },
  errorContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    padding: 20,
  },
  errorText: {
    color: 'red',
    textAlign: 'center',
  },
}); 