# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

SafePath is a React Native mobile application with a Flask backend that provides real-time safety ratings based on location and crime data. The app helps users stay safe by visualizing crime data on interactive maps and providing safety notifications.

## Architecture

- **Frontend**: React Native with Expo Router, using platform-specific implementations for native and web
- **Backend**: Flask API with SQLite database for crime data processing and safety scoring
- **Cross-platform maps**: react-native-maps for native, react-leaflet for web
- **Authentication**: Auth0 integration for user management
- **Data processing**: Pandas for crime data analysis and safety rating calculations

## Development Commands

### Full Stack Development
```bash
# Start both frontend and backend servers
./start.sh

# Alternative manual setup:
# Backend
cd backend
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
python app.py

# Frontend (separate terminal)
cd frontend
npm install
npx expo start
```

### Frontend Only
```bash
cd frontend
npm install
npx expo start              # Development server
npx expo start --web        # Web development
npx expo start --android    # Android device/emulator
npx expo start --ios        # iOS device/simulator
npm run lint                # ESLint
```

### Backend Only
```bash
cd backend
source venv/bin/activate
python app.py
```

## Key Implementation Details

### Platform-Specific Components
- Map components have separate implementations: `MapScreen.native.js` and `MapScreen.web.js`
- Native uses react-native-maps, web uses react-leaflet
- Platform detection via `Platform.OS` for conditional logic

### API Endpoints
- `/api/nearby-crimes?lat={lat}&lon={lon}&radius={radius}` - Crime data within radius
- `/api/safety-rating?lat={lat}&lon={lon}` - Safety rating for location
- Database uses SQLite with reports table for user-generated content

### Navigation Structure
- Currently using direct MapScreen rendering for debugging
- Full navigation stack is commented out in App.js but available
- Expo Router setup present in app/ directory structure

### Authentication
- Auth0 configuration in `src/auth/auth0.ts`
- JWT handling with jose library in backend
- Token validation middleware for protected endpoints

## File Structure Notes

- `src/components/` contains reusable UI components including map implementations
- `src/screens/` contains main screen components
- `backend/crime_utils.py` handles crime data processing logic
- `backend/data/crime_data.csv` contains crime dataset
- Platform-specific styling in `src/styles/`