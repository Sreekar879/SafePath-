import React, { useState, useEffect } from 'react';
import {
  StyleSheet,
  View,
  Text,
  TouchableOpacity,
  ActivityIndicator,
  Alert,
  ScrollView,
  Image,
  Dimensions,
  Switch,
  Platform,
  ImageBackground,
} from 'react-native';
import * as Location from 'expo-location';
import * as Notifications from 'expo-notifications';
import { LinearGradient } from 'expo-linear-gradient';
import { MaterialIcons, FontAwesome, Ionicons } from '@expo/vector-icons';
import axios from 'axios';
import { loginWithAuth0 } from '../auth/auth0'; // adjust path as needed
import jwtDecode from 'jwt-decode';

const API_BASE_URL = 'http://localhost:5001/api';
const { width } = Dimensions.get('window');

const safetyTips = [
  'Stay alert when walking at night.',
  'Report suspicious activity immediately.',
  'Keep your phone charged and accessible.',
  'Share your location with a trusted contact.',
  'Avoid poorly lit areas when possible.',
];

const recentReports = [
  { id: 1, title: 'Suspicious activity', time: '2 min ago', distance: '2 blocks', type: 'danger' },
  { id: 2, title: 'Streetlight out', time: '10 min ago', distance: '1 block', type: 'warning' },
  { id: 3, title: 'Loud noise', time: '20 min ago', distance: '3 blocks', type: 'warning' },
];

function haversine(lat1, lon1, lat2, lon2) {
  const R = 6371000; // meters
  const toRad = (x) => x * Math.PI / 180;
  const dLat = toRad(lat2 - lat1);
  const dLon = toRad(lon2 - lon1);
  const a = Math.sin(dLat/2) * Math.sin(dLat/2) +
            Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) *
            Math.sin(dLon/2) * Math.sin(dLon/2);
  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1-a));
  return R * c;
}

async function fetchDangerZones() {
  const response = await axios.get(`${API_BASE_URL}/danger-zones`);
  return response.data;
}

// Set initialRegion to Chicago for demo/testing
const initialRegion = {
  latitude: 41.8781,
  longitude: -87.6298,
  latitudeDelta: 0.09,
  longitudeDelta: 0.09,
};

export default function HomeScreen({ navigation }) {
  const [location, setLocation] = useState(null);
  const [safetyRating, setSafetyRating] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [dangerZones, setDangerZones] = useState([]);
  const [tipIndex, setTipIndex] = useState(0);
  const [lastUpdated, setLastUpdated] = useState(new Date());
  const [alertsEnabled, setAlertsEnabled] = useState(true);
  const [user, setUser] = useState(null);
  const [accessToken, setAccessToken] = useState(null);

  useEffect(() => {
    setupLocationTracking();
    setupNotifications();
    const tipInterval = setInterval(() => {
      setTipIndex((prev) => (prev + 1) % safetyTips.length);
    }, 5000);
    fetchDangerZones().then(setDangerZones).catch(console.error);
    return () => clearInterval(tipInterval);
  }, []);

  useEffect(() => {
    if (location && dangerZones.length > 0) {
      updateSafetyRating(location.coords);
    }
  }, [location, dangerZones]);

  useEffect(() => {
    if (Platform.OS === 'web' && window.location.hash) {
      const hash = window.location.hash.substring(1); // Remove the #
      const params = new URLSearchParams(hash);
      const accessToken = params.get('access_token');
      const idToken = params.get('id_token');
      if (idToken) {
        const user = jwtDecode(idToken);
        setUser(user);
        setAccessToken(accessToken);
        // Optionally, clear the hash from the URL
        window.location.hash = '';
      }
    }
  }, []);

  const setupNotifications = async () => {
    await Notifications.requestPermissionsAsync();
  };

  const setupLocationTracking = async () => {
    try {
      const { status } = await Location.requestForegroundPermissionsAsync();
      if (status !== 'granted') {
        setError('Location permission denied');
        return;
      }
      const initialLocation = await Location.getCurrentPositionAsync({});
      setLocation(initialLocation);
      await updateSafetyRating(initialLocation.coords);
    } catch (err) {
      setError('Error getting location: ' + err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleLocationUpdate = async (newLocation) => {
    setLocation(newLocation);
  };

  const isUserInDangerZone = (coords) => {
    return dangerZones.some(zone => {
      const dist = haversine(
        coords.latitude,
        coords.longitude,
        zone.location.latitude,
        zone.location.longitude
      );
      return dist <= zone.radius;
    });
  };

  const updateSafetyRating = async (coords) => {
    try {
      if (isUserInDangerZone(coords)) {
        setSafetyRating({ rating: 'Danger', score: 'In Danger Zone' });
        await Notifications.scheduleNotificationAsync({
          content: {
            title: '⚠️ Danger Zone Alert',
            body: 'You have entered a high-risk area. Please exercise caution.',
          },
          trigger: null,
        });
        setLastUpdated(new Date());
        return;
      }
      const response = await axios.get(`${API_BASE_URL}/safety-rating`, {
        params: {
          lat: coords.latitude,
          lon: coords.longitude,
        },
      });
      let { rating, score } = response.data;
      rating = rating.charAt(0).toUpperCase() + rating.slice(1).toLowerCase();
      setSafetyRating({ rating, score });
      setLastUpdated(new Date());
      if (rating === 'Danger') {
        await Notifications.scheduleNotificationAsync({
          content: {
            title: '⚠️ Danger Zone Alert',
            body: 'You have entered a high-risk area. Please exercise caution.',
          },
          trigger: null,
        });
      }
    } catch (err) {
      console.error('Error updating safety rating:', err);
      setSafetyRating({ rating: 'Unknown', score: '-' });
      setLastUpdated(new Date());
    }
  };

  const getRatingColor = (rating) => {
    switch (rating?.toLowerCase()) {
      case 'safe':
        return ['#43e97b', '#38f9d7'];
      case 'caution':
        return ['#f7971e', '#ffd200'];
      case 'danger':
        return ['#f85032', '#e73827'];
      default:
        return ['#757575', '#757575'];
    }
  };

  const getRatingIcon = (rating) => {
    switch (rating?.toLowerCase()) {
      case 'safe':
        return <MaterialIcons name="verified-user" size={40} color="#fff" />;
      case 'caution':
        return <MaterialIcons name="warning" size={40} color="#fff" />;
      case 'danger':
        return <MaterialIcons name="report-problem" size={40} color="#fff" />;
      default:
        return <MaterialIcons name="help-outline" size={40} color="#fff" />;
    }
  };

  const handleLogin = async () => {
    try {
      const { accessToken, user } = await loginWithAuth0();
      setUser(user);
      setAccessToken(accessToken);
    } catch (e) {
      Alert.alert('Login failed', e.message);
    }
  };

  const handleLogout = () => {
    setUser(null);
    setAccessToken(null);
  };

  if (loading) {
    return (
      <LinearGradient colors={["#232526", "#414345"]} style={styles.gradient}>
        <ActivityIndicator size="large" color="#fff" />
      </LinearGradient>
    );
  }

  if (error) {
    return (
      <LinearGradient colors={["#232526", "#414345"]} style={styles.gradient}>
        <Text style={styles.errorText}>{error}</Text>
      </LinearGradient>
    );
  }

  return (
    <LinearGradient colors={["#232526", "#414345"]} style={styles.gradient}>
      <ScrollView contentContainerStyle={{ flexGrow: 1, justifyContent: 'space-between' }}>
        {/* User Greeting */}
        <View style={styles.greetingRow}>
          <View style={{ flexDirection: 'row', alignItems: 'center' }}>
            <FontAwesome name="user-circle" size={36} color="#fff" style={{ marginRight: 10 }} />
            <Text style={styles.greetingText}>Welcome to SafePath!</Text>
          </View>
          {!user && (
            <TouchableOpacity onPress={handleLogin} style={styles.loginBtn}>
              <Text style={styles.loginBtnText}>Login</Text>
            </TouchableOpacity>
          )}
        </View>
        {user && (
          <Text style={styles.loggedInText}>
            Logged in as: {user.email || user.name || user.nickname}
          </Text>
        )}

        {/* Safety Status Card */}
        <LinearGradient colors={getRatingColor(safetyRating?.rating)} style={styles.statusCard}>
          <View style={styles.statusIcon}>{getRatingIcon(safetyRating?.rating)}</View>
          <View style={{ flex: 1 }}>
            <Text style={styles.statusLabel}>Current Safety Status</Text>
            <Text style={styles.statusValue}>{safetyRating?.rating || 'Unknown'}</Text>
            <Text style={styles.statusScore}>Score: {safetyRating?.score}</Text>
            {/* Personalized message */}
            <Text style={styles.personalMsg}>You are in a Safe Zone • Last incident 2 blocks away</Text>
            {/* Last updated timestamp */}
            <Text style={styles.lastUpdated}>Last updated: {lastUpdated.toLocaleTimeString()}</Text>
            {/* Alert toggle */}
            <View style={styles.alertRow}>
              <MaterialIcons name="notifications-active" size={18} color="#fff" style={{ marginRight: 4 }} />
              <Text style={{ color: '#fff', fontSize: 14, marginRight: 8 }}>Alerts</Text>
              <Switch
                value={alertsEnabled}
                onValueChange={setAlertsEnabled}
                thumbColor={alertsEnabled ? '#43e97b' : '#ccc'}
                trackColor={{ true: '#38f9d7', false: '#888' }}
              />
            </View>
          </View>
        </LinearGradient>

        {/* Map Preview Card styled like feedCard, between statusCard and feedCard */}
        <View style={styles.mapCard}>
          <ImageBackground
            source={{ uri: 'https://images.unsplash.com/photo-1506744038136-46273834b3fb?auto=format&fit=crop&w=400&q=80' }}
            style={styles.mapCardImage}
            imageStyle={{ borderRadius: 16 }}
          >
            <TouchableOpacity style={styles.mapCardBtn} onPress={() => navigation.navigate('map')}>
              <Ionicons name="map" size={24} color="#3498db" style={{ marginRight: 8 }} />
              <Text style={styles.mapCardBtnText}>View Map</Text>
            </TouchableOpacity>
          </ImageBackground>
        </View>

        {/* Recent Reports Feed with icons and categories */}
        <View style={styles.feedCard}>
          <Text style={styles.feedTitle}>Recent Reports</Text>
          {recentReports.map((r) => (
            <View key={r.id} style={styles.feedItem}>
              <MaterialIcons
                name={r.type === 'danger' ? 'report-problem' : r.title.toLowerCase().includes('light') ? 'highlight' : r.title.toLowerCase().includes('noise') ? 'volume-up' : 'warning'}
                size={20}
                color={r.type === 'danger' ? '#e74c3c' : '#f1c40f'}
                style={{ marginRight: 8 }}
              />
              <Text style={styles.feedText}>{r.title}</Text>
              <Text style={styles.feedCategory}>{r.type === 'danger' ? 'Criminal Activity' : 'Infrastructure'}</Text>
              <Text style={styles.feedMeta}>{r.time} • {r.distance}</Text>
            </View>
          ))}
        </View>

        {/* Safety Tip Carousel */}
        <View style={styles.tipCard}>
          <Ionicons name="bulb" size={20} color="#fff" style={{ marginRight: 8 }} />
          <Text style={styles.tipText}>{safetyTips[tipIndex]}</Text>
        </View>
        {user && (
          <TouchableOpacity style={styles.logoutCard} onPress={handleLogout}>
            <Ionicons name="log-out" size={20} color="#fff" style={{ marginRight: 8 }} />
            <Text style={styles.tipText}>Logout</Text>
          </TouchableOpacity>
        )}

        {/* Footer */}
        <View style={styles.footer}>
          <Text style={styles.footerText}>Empowering safer journeys, together.</Text>
          <Text style={styles.footerSubText}>© {new Date().getFullYear()} SafePath</Text>
        </View>
      </ScrollView>
      {/* Floating Action Button for Report */}
      <TouchableOpacity
        style={styles.fab}
        onPress={() => Alert.alert('Report', 'Feature coming soon!')}
        activeOpacity={0.8}
      >
        <MaterialIcons name="add-alert" size={32} color="#fff" />
      </TouchableOpacity>
    </LinearGradient>
  );
}

const styles = StyleSheet.create({
  gradient: {
    flex: 1,
  },
  scrollContainer: {
    padding: 24,
    paddingBottom: 40,
    alignItems: 'center',
  },
  greetingRow: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 8,
    marginTop: 10,
    justifyContent: 'space-between',
  },
  greetingText: {
    color: '#fff',
    fontSize: 22,
    fontWeight: 'bold',
  },
  loggedInText: {
    color: '#fff',
    fontSize: 15,
    marginBottom: 10,
    opacity: 0.85,
    alignSelf: 'center',
  },
  statusCard: {
    flexDirection: 'row',
    alignItems: 'center',
    borderRadius: 18,
    padding: 22,
    width: width - 48,
    marginBottom: 18,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.18,
    shadowRadius: 6,
    elevation: 4,
  },
  statusIcon: {
    marginRight: 18,
    alignItems: 'center',
    justifyContent: 'center',
  },
  statusLabel: {
    color: '#fff',
    fontSize: 16,
    fontWeight: '600',
    marginBottom: 2,
  },
  statusValue: {
    color: '#fff',
    fontSize: 32,
    fontWeight: 'bold',
    marginBottom: 2,
  },
  statusScore: {
    color: '#fff',
    fontSize: 16,
    fontWeight: '500',
  },
  mapCard: {
    backgroundColor: '#fff',
    borderRadius: 16,
    width: width - 48,
    height: 140,
    marginBottom: 18,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.10,
    shadowRadius: 4,
    elevation: 2,
    alignItems: 'center',
    justifyContent: 'center',
    overflow: 'hidden',
  },
  mapCardImage: {
    width: '100%',
    height: '100%',
    justifyContent: 'center',
    alignItems: 'center',
  },
  mapCardBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: '#eaf6fb',
    borderRadius: 10,
    paddingVertical: 14,
    paddingHorizontal: 32,
  },
  mapCardBtnText: {
    color: '#3498db',
    fontSize: 18,
    fontWeight: 'bold',
    marginLeft: 10,
  },
  logoutCard: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#2c3e50',
    borderRadius: 14,
    padding: 14,
    width: width - 48,
    marginBottom: 10,
    alignSelf: 'center',
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.10,
    shadowRadius: 4,
    elevation: 2,
    justifyContent: 'center',
  },
  feedCard: {
    backgroundColor: '#fff',
    borderRadius: 16,
    padding: 18,
    width: width - 48,
    marginBottom: 18,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.10,
    shadowRadius: 4,
    elevation: 2,
  },
  feedTitle: {
    fontSize: 18,
    fontWeight: 'bold',
    color: '#2c3e50',
    marginBottom: 10,
  },
  feedItem: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 8,
  },
  feedText: {
    fontSize: 16,
    color: '#2c3e50',
    flex: 1,
  },
  feedMeta: {
    fontSize: 13,
    color: '#888',
    marginLeft: 8,
  },
  tipCard: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#2c3e50',
    borderRadius: 14,
    padding: 14,
    width: width - 48,
    marginBottom: 10,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.10,
    shadowRadius: 4,
    elevation: 2,
  },
  tipText: {
    color: '#fff',
    fontSize: 16,
    fontWeight: '500',
  },
  errorText: {
    color: '#F44336',
    fontSize: 16,
    textAlign: 'center',
    margin: 20,
  },
  personalMsg: {
    color: '#fff',
    fontSize: 14,
    marginBottom: 2,
  },
  lastUpdated: {
    color: '#fff',
    fontSize: 12,
  },
  alertRow: {
    flexDirection: 'row',
    alignItems: 'center',
    marginTop: 8,
  },
  feedCategory: {
    color: '#888',
    fontSize: 12,
    marginLeft: 8,
  },
  fab: {
    position: 'absolute',
    bottom: 20,
    right: 20,
    backgroundColor: '#e74c3c',
    borderRadius: 50,
    width: 60,
    height: 60,
    alignItems: 'center',
    justifyContent: 'center',
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.2,
    shadowRadius: 4,
    elevation: 5,
  },
  footer: {
    alignItems: 'center',
    marginTop: 24,
    marginBottom: 12,
    paddingVertical: 8,
    borderTopWidth: 0.5,
    borderTopColor: 'rgba(255,255,255,0.15)',
  },
  footerText: {
    color: '#fff',
    fontSize: 15,
    opacity: 0.8,
    marginBottom: 2,
  },
  footerSubText: {
    color: '#fff',
    fontSize: 12,
    opacity: 0.5,
  },
  loginBtn: {
    backgroundColor: '#3498db',
    paddingVertical: 6,
    paddingHorizontal: 12,
    borderRadius: 8,
  },
  loginBtnText: {
    color: '#fff',
    fontWeight: '600',
  },
}); 