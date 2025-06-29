import React, { useState, useEffect } from 'react';
import {
  View,
  StyleSheet,
  ActivityIndicator,
  Text,
  TouchableOpacity,
  Platform,
} from 'react-native';
import { WebMap } from '../../src/components/WebMap'; // The .tsx extension is automatically resolved
import ReportModal from '../../src/components/ReportModal'; // Import the modal
import * as Location from 'expo-location';
import { API_URL, MAP_CONFIG } from '../../src/config'; // Adjusted path

// Define a type for our location state
type LocationCoords = {
  latitude: number;
  longitude: number;
};

// Define a type for a single report
type Report = {
  id: string;
  title: string;
  description: string;
  type: 'warning' | 'danger';
  location: {
    latitude: number;
    longitude: number;
  };
};

// Define a type for the report data from the form
type ReportData = {
  title: string;
  description: string;
  type: 'warning' | 'danger';
};

export default function MapScreen() {
  const [loc, setLoc] = useState<LocationCoords | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [zones, setZones] = useState<any[]>([]);
  const [reports, setReports] = useState<Report[]>([]); // Use the Report type
  const [isModalVisible, setIsModalVisible] = useState(false); // State for modal visibility

  useEffect(() => {
    (async () => {
      try {
        const { status } = await Location.requestForegroundPermissionsAsync();
        if (status !== 'granted') {
          setError('Location permission denied');
          return setLoading(false);
        }
        const { coords } = await Location.getCurrentPositionAsync({});
        setLoc(coords);
        let zonesData;
        try {
          const response = await fetch(
            `${API_URL}/api/danger-zones?lat=${coords.latitude}&lon=${coords.longitude}`
          );
          zonesData = await response.json();
          if (!Array.isArray(zonesData)) {
            zonesData = [];
          }
        } catch (err) {
          zonesData = [];
        }
        setZones(zonesData);
        setReports(await fetch(`${API_URL}/api/reports`).then((r) => r.json()));
      } catch (e) {
        console.error(e);
        setError('Failed to load map data');
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  const handleReportSubmit = async (reportData: ReportData) => {
    if (!loc) {
      alert('Could not get your location. Please try again.');
      return;
    }

    const newReportPayload = {
      ...reportData,
      latitude: loc.latitude,
      longitude: loc.longitude,
    };

    try {
      const response = await fetch(`${API_URL}/api/reports`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(newReportPayload),
      });

      if (!response.ok) {
        throw new Error('Failed to submit report');
      }

      const createdReport = await response.json();

      // Ensure the new report has a location object for the map
      const reportWithLocation = {
        ...createdReport,
        location: {
          latitude: createdReport.latitude,
          longitude: createdReport.longitude,
        },
      };

      // Add the new report to the existing reports list to update the map
      setReports((prevReports) => [...prevReports, reportWithLocation]);

      setIsModalVisible(false); // Close modal on success
    } catch (e) {
      console.error(e);
      alert('There was an error submitting your report.');
    }
  };

  const renderMap = () => {
    if (loading) {
      return (
        <View style={styles.fullScreenContainer}>
          <ActivityIndicator size="large" />
        </View>
      );
    }

    if (error || !loc) {
      return (
        <View style={styles.fullScreenContainer}>
          <Text style={styles.errorText}>{error || 'No location available'}</Text>
        </View>
      );
    }

    // Always render the map, even if zones is empty
    const initialRegion = {
      latitude: loc.latitude,
      longitude: loc.longitude,
      latitudeDelta: MAP_CONFIG.initialRegion.latitudeDelta,
      longitudeDelta: MAP_CONFIG.initialRegion.longitudeDelta,
    };

    if (Platform.OS === 'web') {
      return (
        <WebMap
          initialRegion={initialRegion}
          dangerZones={zones}
          userReports={reports}
          setReports={setReports}
        />
      );
    }

    // Placeholder for native platform
    return (
      <View style={styles.fullScreenContainer}>
        <Text>Native map view not implemented yet.</Text>
      </View>
    );
  };

  return (
    <View style={styles.container}>
      {renderMap()}
      <TouchableOpacity
        style={styles.fab}
        onPress={() => setIsModalVisible(true)} // Open the modal
      >
        <Text style={styles.fabText}>+</Text>
      </TouchableOpacity>
      <ReportModal
        visible={isModalVisible}
        onClose={() => setIsModalVisible(false)} // Close the modal
        onSubmit={handleReportSubmit}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    position: 'relative',
  },
  fullScreenContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    backgroundColor: '#f5f5f5',
  },
  errorText: {
    color: 'red',
    textAlign: 'center',
    fontSize: 16,
  },
  fab: {
    position: 'absolute',
    right: 30,
    bottom: 30,
    backgroundColor: '#2c3e50',
    width: 60,
    height: 60,
    borderRadius: 30,
    justifyContent: 'center',
    alignItems: 'center',
    elevation: 8, // Android shadow
    shadowColor: '#000', // iOS shadow
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.3,
    shadowRadius: 4,
    zIndex: 10,
  },
  fabText: {
    fontSize: 30,
    color: 'white',
    lineHeight: 32, // Adjust to center the '+' vertically
  },
}); 