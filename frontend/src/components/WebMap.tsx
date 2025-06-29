// src/components/WebMap.js
import React, { useState, useEffect, Suspense, useRef } from 'react';
import { View, Text, StyleSheet, Platform } from 'react-native';
import { API_URL } from '../config';

// 1) Placeholder shown while Leaflet/react-leaflet load (or on native)
const MapPlaceholder = () => (
  <View style={styles.placeholder}>
    <Text>Loading map…</Text>
  </View>
);

// Define types for our component props
type LocationCoords = {
  latitude: number;
  longitude: number;
  latitudeDelta: number;
  longitudeDelta: number;
};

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

type Zone = {
  id: string;
  radius: number;
  strokeColor?: string;
  fillColor?: string;
  location: {
    latitude: number;
    longitude: number;
  };
};

// Define a shared MapProps interface
export interface MapProps {
  initialRegion: {
    latitude: number;
    longitude: number;
    latitudeDelta: number;
    longitudeDelta: number;
  };
  dangerZones?: any[];
  userReports?: any[];
  setReports?: (updater: (prev: any[]) => any[]) => void;
}

// 2) Lazy-load Leaflet + React-Leaflet only in a browser
const LazyLeafletMap = React.lazy(async () => {
  if (typeof window === 'undefined') {
    // SSR or native: return a no-op component with the same props signature
    return { default: ((props: MapProps) => null) as React.ComponentType<MapProps> };
  }

  // a) Import Leaflet
  // @ts-ignore
  const L = (await import('leaflet')).default;

  // b) Fix default icon URLs
  delete L.Icon.Default.prototype._getIconUrl;
  L.Icon.Default.mergeOptions({
    iconRetinaUrl:
      'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-icon-2x.png',
    iconUrl:
      'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-icon.png',
    shadowUrl:
      'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-shadow.png',
  });

  // c) Import React-Leaflet components and HeatmapLayer
  const { MapContainer, TileLayer, Circle, Marker, Popup } = await import('react-leaflet');
  // @ts-ignore
  const { HeatmapLayer } = await import('react-leaflet-heatmap-layer-v3');

  // d) Build custom danger/warning icons
  const makeIcon = (color: string) =>
    new L.Icon({
      iconUrl: `https://raw.githubusercontent.com/pointhi/leaflet-color-markers/master/img/marker-icon-${color}.png`,
      shadowUrl:
        'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-shadow.png',
      iconSize: [25, 41],
      iconAnchor: [12, 41],
      popupAnchor: [1, -34],
      shadowSize: [41, 41],
    });
  const dangerIcon = makeIcon('red');
  const warningIcon = makeIcon('orange');

  // e) Return the map component
  return {
    default: function LeafletMapComponent({ initialRegion, dangerZones = [], userReports = [], setReports }: MapProps) {
      const [mapInstance, setMapInstance] = React.useState<any>(null);
      const [heatmapPoints, setHeatmapPoints] = React.useState<any[]>([]);
      const [dbscanZones, setDbscanZones] = React.useState<any[]>([]);

      // Convert RN "delta" into a Leaflet zoom level
      const center = [initialRegion.latitude, initialRegion.longitude];
      const zoom = Math.max(
        1,
        Math.min(18, Math.log2(360 / (initialRegion.latitudeDelta || 0.0922)) - 1)
      );

      // Fetch live crime data for heatmap
      React.useEffect(() => {
        async function fetchLiveCrimes() {
          try {
            // Always use Chicago for demo/testing
            const chicagoLat = 41.8781;
            const chicagoLon = -87.6298;
            const res = await fetch(
              `http://localhost:5001/api/live-crimes?lat=${chicagoLat}&lon=${chicagoLon}&radius_m=5000&days=30`
            );
            const data = await res.json();
            console.log('Fetched heatmap points:', data);
            setHeatmapPoints(
              data.map((c: any) => ({
                lat: c.latitude,
                lng: c.longitude,
                intensity: 1,
              }))
            );
          } catch (e) {
            setHeatmapPoints([]);
          }
        }
        fetchLiveCrimes();
      }, []); // Only run once on mount

      // Fetch DBSCAN clusters for danger zones
      React.useEffect(() => {
        async function fetchDangerZones() {
          try {
            // Always use Chicago for demo/testing
            const chicagoLat = 41.8781;
            const chicagoLon = -87.6298;
            const res = await fetch(
              `http://localhost:5001/api/danger-zones?lat=${chicagoLat}&lon=${chicagoLon}`
            );
            const data = await res.json();
            setDbscanZones(data);
          } catch (e) {
            setDbscanZones([]);
          }
        }
        fetchDangerZones();
      }, []); // Only run once on mount

      React.useEffect(() => {
        if (mapInstance) {
          const handleResize = () => {
            setTimeout(() => mapInstance.invalidateSize(), 200);
          };
          window.addEventListener('resize', handleResize);
          handleResize();
          return () => window.removeEventListener('resize', handleResize);
        }
      }, [mapInstance]);

      return (
        <MapContainer
          style={styles.mapAbsolute}
          center={center}
          zoom={zoom}
          scrollWheelZoom={true}
          whenCreated={setMapInstance}
        >
          <TileLayer
            attribution='&copy; <a href="https://www.maptiler.com/copyright/" target="_blank">&copy; MapTiler</a> <a href="https://www.openstreetmap.org/copyright" target="_blank">&copy; OpenStreetMap contributors</a>'
            url="https://api.maptiler.com/maps/streets-v2/{z}/{x}/{y}.png?key=FNho1kuDdBbzqOdmpsmN"
          />
          {/* Heatmap overlay */}
          {heatmapPoints.length > 0 && (
            console.log('Rendering heatmap with points:', heatmapPoints),
            <HeatmapLayer
              fitBoundsOnLoad
              fitBoundsOnUpdate
              points={heatmapPoints}
              longitudeExtractor={(m: any) => m.lng}
              latitudeExtractor={(m: any) => m.lat}
              intensityExtractor={(m: any) => m.intensity}
              max={1}
              radius={20}
              blur={15}
            />
          )}
          {/* DBSCAN danger zone overlays */}
          {dbscanZones.map((z: any) => (
            <Circle
              key={z.id}
              center={[z.location.latitude, z.location.longitude]}
              radius={z.radius}
              pathOptions={{
                color: z.strokeColor || 'rgba(255,0,0,0.5)',
                fillColor: z.fillColor || 'rgba(255,0,0,0.2)',
                fillOpacity: 0.4,
              }}
              interactive={true}
            >
              <Popup>{z.description}</Popup>
            </Circle>
          ))}
          {dangerZones.map((z: any) => (
            <Circle
              key={z.id}
              center={[z.location.latitude, z.location.longitude]}
              radius={z.radius}
              pathOptions={{
                color: z.strokeColor || 'rgba(255,0,0,0.5)',
                fillColor: z.fillColor || 'rgba(255,0,0,0.2)',
                fillOpacity: 0.4,
              }}
            />
          ))}
          {userReports.map((r: any) => (
            <Marker
              key={r.id}
              position={[r.location.latitude, r.location.longitude]}
              icon={r.type === 'danger' ? dangerIcon : warningIcon}
            >
              <Popup>
                <div>
                  <h3>{r.title}</h3>
                  <p>{r.description}</p>
                  {setReports && (
                    <button
                      style={{ background: 'red', color: 'white', border: 'none', borderRadius: 4, padding: '4px 8px', cursor: 'pointer', marginTop: 8 }}
                      onClick={async () => {
                        await fetch(`${API_URL}/api/reports/${r.id}`, { method: 'DELETE' });
                        setReports((prev: any[]) => prev.filter((report: any) => report.id !== r.id));
                      }}
                    >
                      Delete
                    </button>
                  )}
                </div>
              </Popup>
            </Marker>
          ))}
        </MapContainer>
      );
    },
  };
});

// WebMap wrapper that implements the "flex + absolute-fill" pattern
export function WebMap({
  initialRegion,
  dangerZones = [],
  userReports = [],
  setReports,
}: MapProps) {
  console.log('WebMap component rendered');
  const [isClient, setIsClient] = useState(false);
  useEffect(() => {
    setIsClient(true);
  }, []);

  if (!isClient || Platform.OS !== 'web') {
    console.log('WebMap: Not rendering map (isClient:', isClient, ', Platform.OS:', Platform.OS, ')');
    return <MapPlaceholder />;
  }

  console.log('WebMap: Rendering LazyLeafletMap');

  // The parent View provides the flex container, and MapContainer will fill it.
  return (
    <View style={styles.container}>
      <Suspense fallback={<MapPlaceholder />}>
        <LazyLeafletMap
          initialRegion={initialRegion}
          dangerZones={dangerZones}
          userReports={userReports}
          setReports={setReports}
        />
      </Suspense>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    position: 'relative',
  },
  mapAbsolute: {
    position: 'absolute',
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
  },
  placeholder: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    backgroundColor: '#f5f5f5',
  },
});
