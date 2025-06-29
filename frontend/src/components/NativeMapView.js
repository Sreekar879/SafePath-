import React from 'react';
import { View, Text, StyleSheet } from 'react-native';
import MapView, { Marker, Circle } from 'react-native-maps';

export const NativeMapView = ({ region, onRegionChange, children, style }) => (
  <MapView
    style={[styles.map, style]}
    region={region}
    onRegionChangeComplete={onRegionChange}
    showsUserLocation
    showsMyLocationButton
  >
    {children}
  </MapView>
);

export const NativeMapMarker = ({ coordinate, title, description, children }) => (
  <Marker
    coordinate={coordinate}
    title={title}
    description={description}
  >
    {children}
  </Marker>
);

export const NativeMapCircle = ({ center, radius, strokeColor, fillColor }) => (
  <Circle
    center={center}
    radius={radius}
    strokeColor={strokeColor}
    fillColor={fillColor}
  />
);

const styles = StyleSheet.create({
  map: {
    width: '100%',
    height: '100%',
  },
}); 