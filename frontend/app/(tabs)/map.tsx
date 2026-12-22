import React, { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Platform, ScrollView, StyleSheet, Text, TextInput, TouchableOpacity, View } from 'react-native';
import * as Location from 'expo-location';
import { WebMap } from '../../src/components/WebMap';
import { API_URL, MAP_CONFIG } from '../../src/config';
import type { IncidentResult } from '../../src/services/incidents';

type Selection = { latitude: number; longitude: number; radius: string; start: string; end: string; source: string };
const dateString = (date: Date) => date.toISOString().slice(0, 10);

export default function MapScreen() {
  const [latitude, setLatitude] = useState('');
  const [longitude, setLongitude] = useState('');
  const [radius, setRadius] = useState('5000');
  const [start, setStart] = useState(() => dateString(new Date(Date.now() - 30 * 86400000)));
  const [end, setEnd] = useState(() => dateString(new Date()));
  const [source, setSource] = useState('crimeometer');
  const [selection, setSelection] = useState<Selection | null>(null);
  const [result, setResult] = useState<IncidentResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [locating, setLocating] = useState(false);
  const [error, setError] = useState('');
  const requestId = useRef(0);
  const controller = useRef<AbortController | null>(null);
  const locationRequest = useRef(0);

  useEffect(() => () => { controller.current?.abort(); locationRequest.current += 1; }, []);

  const search = async (lat = latitude, lon = longitude) => {
    locationRequest.current += 1;
    setLocating(false);
    const id = ++requestId.current;
    controller.current?.abort();
    setResult(null);
    setError('');
    setLoading(false);
    setSelection(null);
    const parsedLat = Number(lat), parsedLon = Number(lon), parsedRadius = Number(radius);
    if (!lat.trim() || !lon.trim() || !Number.isFinite(parsedLat) || !Number.isFinite(parsedLon)
      || parsedLat < -90 || parsedLat > 90 || parsedLon < -180 || parsedLon > 180) {
      setError('Enter a latitude from -90 to 90 and longitude from -180 to 180.');
      return;
    }
    if (!Number.isFinite(parsedRadius) || parsedRadius < 100 || parsedRadius > 50000) {
      setError('Radius must be between 100 and 50,000 meters.');
      return;
    }
    setSelection({ latitude: parsedLat, longitude: parsedLon, radius, start, end, source });
    setLoading(true);
    const abort = new AbortController();
    controller.current = abort;
    const timeout = setTimeout(() => abort.abort(), 18000);
    try {
      const params = new URLSearchParams({ lat, lon, radius_m: radius, start_date: start, end_date: end, source });
      const response = await fetch(`${API_URL}/api/incidents?${params}`, { signal: abort.signal });
      const data: IncidentResult = await response.json();
      if (id !== requestId.current) return;
      if (!Array.isArray(data.incidents) || !['ok', 'partial', 'unavailable', 'invalid_query'].includes(data.status)) {
        throw new Error('Invalid response');
      }
      if (data.status === 'invalid_query') { setError(data.message); return; }
      if (!response.ok && data.status !== 'unavailable') throw new Error('Request failed');
      setResult(data);
    } catch {
      if (id === requestId.current) {
        setResult({ status: 'unavailable', incidents: [], message: 'Could not retrieve incident data. Check the API connection and try again.' });
      }
    } finally {
      clearTimeout(timeout);
      if (id === requestId.current) setLoading(false);
    }
  };

  const handleLocate = async () => {
    const id = ++locationRequest.current;
    setLocating(true);
    setError('');
    try {
      const permission = await Location.requestForegroundPermissionsAsync();
      if (permission.status !== 'granted') throw new Error('Permission denied');
      const position = await Location.getCurrentPositionAsync({});
      if (id !== locationRequest.current) return;
      const lat = position.coords.latitude.toFixed(6), lon = position.coords.longitude.toFixed(6);
      setLatitude(lat); setLongitude(lon);
      void search(lat, lon);
    } catch {
      if (id === locationRequest.current) setError('Location unavailable. Enter coordinates to choose an area.');
    } finally {
      if (id === locationRequest.current) setLocating(false);
    }
  };

  const selectOnMap = (lat: number, lon: number) => {
    setLatitude(lat.toFixed(6)); setLongitude(lon.toFixed(6));
    void search(lat.toFixed(6), lon.toFixed(6));
  };

  return (
    <View style={styles.screen}>
      <ScrollView style={styles.panel} contentContainerStyle={styles.panelContent}>
        <Text style={styles.heading}>Nearby incidents</Text>
        <Text>Choose a location and date range. Click the map to search another area.</Text>
        <View style={styles.fields}>
          {[
            { label: 'Latitude', value: latitude, change: setLatitude, placeholder: 'e.g. 43.0731' },
            { label: 'Longitude', value: longitude, change: setLongitude, placeholder: 'e.g. -89.4012' },
            { label: 'Radius (meters)', value: radius, change: setRadius, placeholder: '5000' },
            { label: 'From (UTC)', value: start, change: setStart, placeholder: 'YYYY-MM-DD' },
            { label: 'Through (UTC)', value: end, change: setEnd, placeholder: 'YYYY-MM-DD' },
          ].map(field => (
            <View key={field.label} style={styles.field}>
              <Text>{field.label}</Text>
              <TextInput accessibilityLabel={field.label} value={field.value} onChangeText={field.change}
                placeholder={field.placeholder} style={styles.input} autoCapitalize="none" />
            </View>
          ))}
        </View>
        <View style={styles.actions}>
          {['crimeometer', 'local'].map(value => (
            <TouchableOpacity key={value} accessibilityRole="button" accessibilityState={{ selected: source === value }}
              onPress={() => setSource(value)} style={[styles.source, source === value && styles.selected]}>
              <Text>{value === 'local' ? 'Local dataset (unverified)' : 'CrimeoMeter'}</Text>
            </TouchableOpacity>
          ))}
          <TouchableOpacity accessibilityRole="button" onPress={() => void search()} style={styles.button}>
            <Text style={styles.buttonText}>Search area</Text>
          </TouchableOpacity>
          <TouchableOpacity accessibilityRole="button" onPress={() => void handleLocate()} disabled={locating} style={styles.source}>
            <Text>{locating ? 'Locating…' : 'Use my location'}</Text>
          </TouchableOpacity>
        </View>
        {source === 'local' && <Text style={styles.note}>Explicit local-file mode. The bundled file has unverified provenance and contains dates in May–July 2025.</Text>}
        {!!error && <Text accessibilityRole="alert" style={styles.error}>{error}</Text>}
        {loading && <View style={styles.actions}><ActivityIndicator /><Text>Loading incidents…</Text></View>}
        {selection && <Text style={styles.note}>Applied search: {selection.latitude.toFixed(4)}, {selection.longitude.toFixed(4)} · {selection.radius} m · {selection.start}–{selection.end} UTC</Text>}
        {result && <View accessibilityLiveRegion="polite" style={styles.status}>
          <Text style={styles.statusTitle}>{result.status === 'unavailable' ? 'Data unavailable' :
            `${result.incidents.length} matching incidents${result.status === 'partial' ? ' (partial results)' : ''}`}</Text>
          <Text>{result.message}</Text>
          <Text>Source: {result.source?.name || (selection?.source === 'local' ? 'Local dataset (unverified)' : 'CrimeoMeter')}</Text>
          {result.retrieved_at && <Text>Retrieved: {new Date(result.retrieved_at).toLocaleString()} — retrieval time, not source freshness.</Text>}
          {result.latest_incident_at && <Text>Latest returned incident: {new Date(result.latest_incident_at).toLocaleString()}</Text>}
        </View>}
      </ScrollView>
      {Platform.OS === 'web' ? <WebMap
        initialRegion={{ ...MAP_CONFIG.initialRegion, ...(selection || {}) }}
        incidents={result?.incidents || []} radiusM={Number(selection?.radius || 5000)} onSelectLocation={selectOnMap}
      /> : <Text style={styles.note}>This map view is currently available on web.</Text>}
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: '#fff' },
  panel: { flexGrow: 0, maxHeight: '50%' },
  panelContent: { padding: 16, gap: 10 },
  heading: { fontSize: 22, fontWeight: '600', color: '#172b4d' },
  fields: { flexDirection: 'row', flexWrap: 'wrap', gap: 12 },
  field: { minWidth: 140, gap: 4 },
  input: { borderWidth: 1, borderColor: '#94a3b8', borderRadius: 5, padding: 8, backgroundColor: '#fff' },
  actions: { flexDirection: 'row', flexWrap: 'wrap', gap: 10, alignItems: 'center' },
  source: { padding: 10, borderWidth: 1, borderColor: '#94a3b8', borderRadius: 5 },
  selected: { backgroundColor: '#dbeafe', borderColor: '#2563eb' },
  button: { padding: 11, borderRadius: 5, backgroundColor: '#1d4ed8' },
  buttonText: { color: '#fff', fontWeight: '600' },
  error: { color: '#b91c1c' },
  note: { color: '#475569', fontSize: 12 },
  status: { padding: 10, backgroundColor: '#f1f5f9', borderRadius: 5, gap: 4 },
  statusTitle: { fontWeight: '600' },
});
