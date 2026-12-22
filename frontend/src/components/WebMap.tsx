import React, { Suspense, useEffect, useState } from 'react';
import { Platform, StyleSheet, Text, View } from 'react-native';
import type { Incident } from '../services/incidents';

export interface MapProps {
  initialRegion: {
    latitude: number;
    longitude: number;
    latitudeDelta: number;
    longitudeDelta: number;
  };
  incidents?: Incident[];
  radiusM?: number;
  onSelectLocation?: (latitude: number, longitude: number) => void;
  // Retained for older screens; the active map uses only filtered incidents.
  dangerZones?: any[];
  userReports?: any[];
}

const LazyMap = React.lazy(async () => {
  const { MapContainer, TileLayer, Circle, CircleMarker, Popup, useMap, useMapEvents } = await import('react-leaflet');

  function MapSelection({ initialRegion, onSelectLocation }: MapProps) {
    const map = useMap();
    useEffect(() => {
      map.panTo([initialRegion.latitude, initialRegion.longitude]);
    }, [initialRegion.latitude, initialRegion.longitude, map]);
    useMapEvents({
      click(event) { onSelectLocation?.(event.latlng.lat, event.latlng.lng); },
    });
    return null;
  }

  function IncidentMap(props: MapProps) {
    const { initialRegion, incidents = [], radiusM = 5000 } = props;
    const center: [number, number] = [initialRegion.latitude, initialRegion.longitude];
    return (
      <MapContainer center={center} zoom={12} scrollWheelZoom style={{ width: '100%', height: '100%' }}>
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <MapSelection {...props} />
        <Circle center={center} radius={radiusM} pathOptions={{ color: '#2563eb', fillOpacity: 0.04, weight: 1 }} />
        <CircleMarker center={center} radius={6} pathOptions={{ color: '#2563eb', fillOpacity: 1 }}>
          <Popup>Selected search location</Popup>
        </CircleMarker>
        {incidents.map((incident, index) => (
          <CircleMarker key={`${incident.id}-${index}`} center={[incident.latitude, incident.longitude]}
            radius={5} pathOptions={{ color: '#b45309', fillOpacity: 0.7 }}>
            <Popup>
              <strong>{incident.type}</strong><br />
              {new Date(incident.timestamp).toLocaleString()}<br />
              {Math.round(incident.distance_m)} m from selected location<br />
              Source: {incident.source}
            </Popup>
          </CircleMarker>
        ))}
      </MapContainer>
    );
  }
  return { default: IncidentMap };
});

export function WebMap(props: MapProps) {
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  if (!mounted || Platform.OS !== 'web') return <Text>Loading map…</Text>;
  return (
    <View style={styles.container}>
      <Suspense fallback={<Text>Loading map…</Text>}><LazyMap {...props} /></Suspense>
    </View>
  );
}

const styles = StyleSheet.create({ container: { flex: 1, minHeight: 320 } });
