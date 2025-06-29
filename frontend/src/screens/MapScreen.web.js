// src/screens/MapScreen.web.js
import React from 'react';
import {
  View,
  StyleSheet,
} from 'react-native';
import { WebMap } from '../components/WebMap';

export default function MapScreenWeb() {
  // Always use Chicago for demo/testing
  const initialRegion = {
    latitude: 41.8781,
    longitude: -87.6298,
    latitudeDelta: 0.09,
    longitudeDelta: 0.09,
  };

  // Optionally, use empty arrays for dangerZones and reports for now
  const zones = [];
  const reports = [];

  return (
    <View style={styles.container}>
      <WebMap
        initialRegion={initialRegion}
        dangerZones={zones}
        userReports={reports}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
  },
});
