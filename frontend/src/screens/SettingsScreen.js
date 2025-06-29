import React, { useState, useEffect } from 'react';
import {
  StyleSheet,
  View,
  Text,
  Switch,
  TouchableOpacity,
  ScrollView,
  Alert,
} from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import * as Notifications from 'expo-notifications';

export default function SettingsScreen() {
  const [settings, setSettings] = useState({
    notificationsEnabled: true,
    locationUpdatesEnabled: true,
    darkMode: false,
    updateInterval: 10, // seconds
  });

  useEffect(() => {
    loadSettings();
  }, []);

  const loadSettings = async () => {
    try {
      const savedSettings = await AsyncStorage.getItem('appSettings');
      if (savedSettings) {
        setSettings(JSON.parse(savedSettings));
      }
    } catch (err) {
      console.error('Error loading settings:', err);
    }
  };

  const saveSettings = async (newSettings) => {
    try {
      await AsyncStorage.setItem('appSettings', JSON.stringify(newSettings));
      setSettings(newSettings);
    } catch (err) {
      console.error('Error saving settings:', err);
    }
  };

  const toggleSetting = async (key) => {
    const newSettings = {
      ...settings,
      [key]: !settings[key],
    };

    if (key === 'notificationsEnabled') {
      if (!settings[key]) {
        const { status } = await Notifications.requestPermissionsAsync();
        if (status !== 'granted') {
          Alert.alert(
            'Permission Denied',
            'Please enable notifications in your device settings to receive safety alerts.'
          );
          return;
        }
      }
    }

    await saveSettings(newSettings);
  };

  const updateInterval = async (seconds) => {
    const newSettings = {
      ...settings,
      updateInterval: seconds,
    };
    await saveSettings(newSettings);
  };

  return (
    <ScrollView style={styles.container}>
      <View style={styles.section}>
        <Text style={styles.sectionTitle}>Notifications</Text>
        <View style={styles.settingItem}>
          <Text style={styles.settingLabel}>Safety Alerts</Text>
          <Switch
            value={settings.notificationsEnabled}
            onValueChange={() => toggleSetting('notificationsEnabled')}
            trackColor={{ false: '#767577', true: '#2c3e50' }}
            thumbColor={settings.notificationsEnabled ? '#fff' : '#f4f3f4'}
          />
        </View>
      </View>

      <View style={styles.section}>
        <Text style={styles.sectionTitle}>Location</Text>
        <View style={styles.settingItem}>
          <Text style={styles.settingLabel}>Background Updates</Text>
          <Switch
            value={settings.locationUpdatesEnabled}
            onValueChange={() => toggleSetting('locationUpdatesEnabled')}
            trackColor={{ false: '#767577', true: '#2c3e50' }}
            thumbColor={settings.locationUpdatesEnabled ? '#fff' : '#f4f3f4'}
          />
        </View>
      </View>

      <View style={styles.section}>
        <Text style={styles.sectionTitle}>Update Interval</Text>
        <View style={styles.intervalContainer}>
          {[5, 10, 15, 30].map((seconds) => (
            <TouchableOpacity
              key={seconds}
              style={[
                styles.intervalButton,
                settings.updateInterval === seconds && styles.intervalButtonActive,
              ]}
              onPress={() => updateInterval(seconds)}
            >
              <Text
                style={[
                  styles.intervalButtonText,
                  settings.updateInterval === seconds && styles.intervalButtonTextActive,
                ]}
              >
                {seconds}s
              </Text>
            </TouchableOpacity>
          ))}
        </View>
      </View>

      <View style={styles.section}>
        <Text style={styles.sectionTitle}>Appearance</Text>
        <View style={styles.settingItem}>
          <Text style={styles.settingLabel}>Dark Mode</Text>
          <Switch
            value={settings.darkMode}
            onValueChange={() => toggleSetting('darkMode')}
            trackColor={{ false: '#767577', true: '#2c3e50' }}
            thumbColor={settings.darkMode ? '#fff' : '#f4f3f4'}
          />
        </View>
      </View>

      <View style={styles.section}>
        <TouchableOpacity
          style={styles.clearButton}
          onPress={() => {
            Alert.alert(
              'Clear Settings',
              'Are you sure you want to reset all settings to default?',
              [
                {
                  text: 'Cancel',
                  style: 'cancel',
                },
                {
                  text: 'Reset',
                  style: 'destructive',
                  onPress: async () => {
                    await AsyncStorage.removeItem('appSettings');
                    setSettings({
                      notificationsEnabled: true,
                      locationUpdatesEnabled: true,
                      darkMode: false,
                      updateInterval: 10,
                    });
                  },
                },
              ]
            );
          }}
        >
          <Text style={styles.clearButtonText}>Reset to Default Settings</Text>
        </TouchableOpacity>
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#f5f5f5',
  },
  section: {
    backgroundColor: '#fff',
    marginVertical: 8,
    padding: 16,
    borderRadius: 8,
    marginHorizontal: 16,
    elevation: 2,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 1 },
    shadowOpacity: 0.2,
    shadowRadius: 1.41,
  },
  sectionTitle: {
    fontSize: 18,
    fontWeight: 'bold',
    color: '#2c3e50',
    marginBottom: 16,
  },
  settingItem: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingVertical: 8,
  },
  settingLabel: {
    fontSize: 16,
    color: '#2c3e50',
  },
  intervalContainer: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    marginTop: 8,
  },
  intervalButton: {
    paddingVertical: 8,
    paddingHorizontal: 16,
    borderRadius: 20,
    backgroundColor: '#f0f0f0',
    marginHorizontal: 4,
  },
  intervalButtonActive: {
    backgroundColor: '#2c3e50',
  },
  intervalButtonText: {
    color: '#2c3e50',
    fontSize: 14,
    fontWeight: '500',
  },
  intervalButtonTextActive: {
    color: '#fff',
  },
  clearButton: {
    backgroundColor: '#fff',
    padding: 16,
    borderRadius: 8,
    alignItems: 'center',
    marginTop: 16,
    marginBottom: 32,
  },
  clearButtonText: {
    color: '#F44336',
    fontSize: 16,
    fontWeight: '500',
  },
}); 