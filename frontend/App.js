// App.js  (or app/_layout.tsx)
import React from 'react';
import { Platform, View } from 'react-native';

// Import screens
import MapScreen from './src/screens/MapScreen';
// We are temporarily disabling navigation to debug the map layout issue
// import HomeScreen from './src/screens/HomeScreen';
// import SettingsScreen from './src/screens/SettingsScreen';
// import { NavigationContainer } from '@react-navigation/native';
// import { createNativeStackNavigator } from '@react-navigation/native-stack';
// import { StatusBar } from 'expo-status-bar';
// import { SafeAreaProvider } from 'react-native-safe-area-context';

// const Stack = createNativeStackNavigator();

export default function App() {
  // For debugging, we render the MapScreen directly.
  // The bundler will automatically pick MapScreen.web.js on web
  // and MapScreen.native.js (or MapScreen.js) on mobile.
  return <MapScreen />;

  /*
  // Original navigation code is commented out below
  return (
    <SafeAreaProvider>
      <NavigationContainer>
        <Stack.Navigator
          initialRouteName="Home"
          screenOptions={{
            headerStyle: {
              backgroundColor: '#2c3e50',
            },
            headerTintColor: '#fff',
            headerTitleStyle: {
              fontWeight: 'bold',
            },
          }}
        >
          <Stack.Screen 
            name="Home" 
            component={HomeScreen}
            options={{ title: 'SafePath' }}
          />
          <Stack.Screen 
            name="Map" 
            component={MapScreen}
            options={{ title: 'Safety Map' }}
          />
          <Stack.Screen 
            name="Settings" 
            component={SettingsScreen}
            options={{ title: 'Settings' }}
          />
        </Stack.Navigator>
        <StatusBar style="light" />
      </NavigationContainer>
    </SafeAreaProvider>
  );
  */
}
