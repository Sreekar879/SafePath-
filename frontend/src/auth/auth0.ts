import * as WebBrowser from 'expo-web-browser';
import { jwtDecode } from 'jwt-decode';
import Constants from 'expo-constants';
import { Platform } from 'react-native';

const domain = 'dev-i04mgjr07fcdcdqb.us.auth0.com';
const clientId = 'gDRBSYkY5uv1sgi3B6fsfUYadeUKNJuO';

export async function loginWithAuth0() {
  console.log('Starting Auth0 login...');
  
  // Use http://localhost:19006 for web, exp://... for mobile
  let redirectUri;
  if (Platform.OS === 'web') {
    redirectUri = window.location.origin; // e.g., http://localhost:19006
  } else {
    redirectUri = Constants.expoConfig?.hostUri
      ? `exp://${Constants.expoConfig.hostUri}`
      : 'exp://localhost:8081';
  }
  console.log('Using redirect URI:', redirectUri);
  
  // Add a nonce for id_token
  const nonce = Math.random().toString(36).substring(2);
  const authUrl =
    `https://${domain}/authorize` +
    `?client_id=${clientId}` +
    `&response_type=id_token token` +
    `&scope=openid profile email` +
    `&redirect_uri=${encodeURIComponent(redirectUri)}` +
    `&nonce=${nonce}`;

  if (Platform.OS === 'web') {
    // For web, redirect directly to Auth0
    window.location.assign(authUrl);
    return;
  }

  try {
    const result = await WebBrowser.openAuthSessionAsync(authUrl, redirectUri);
    console.log('Auth result:', result);

    if (result.type === 'success' && result.url) {
      // Parse the URL to extract the id_token and access token
      const url = new URL(result.url);
      const fragment = url.hash.substring(1); // Remove the # symbol
      const params = new URLSearchParams(fragment);
      const accessToken = params.get('access_token');
      const idToken = params.get('id_token');

      if (idToken) {
        const user = jwtDecode(idToken);
        console.log('Decoded user:', user);
        return {
          accessToken,
          user,
        };
      }
    }
    
    console.log('Auth failed - result type:', result.type);
    throw new Error('Authentication failed');
  } catch (error) {
    console.error('Auth0 login error:', error);
    throw error;
  }
} 