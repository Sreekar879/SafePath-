# SafePath

SafePath is a mobile application that helps users stay safe by providing real-time safety ratings based on their location and local crime data.

## Features

- Real-time GPS location tracking
- Live safety ratings (Safe, Caution, Danger)
- Interactive map with crime data visualization
- Push notifications for dangerous areas
- Backend API for crime data processing and safety scoring

## Project Structure

```
SafePath/
├── frontend/           # React Native (Expo) application
│   ├── src/
│   │   ├── components/
│   │   ├── screens/
│   │   ├── services/
│   │   └── utils/
│   └── App.js
├── backend/           # Flask API
│   ├── app.py
│   ├── crime_utils.py
│   └── data/
└── README.md
```

## Setup Instructions

### Backend Setup

1. Navigate to the backend directory:
   ```bash
   cd backend
   ```

2. Create a virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

4. Start the Flask server:
   ```bash
   python app.py
   ```

### Frontend Setup

1. Navigate to the frontend directory:
   ```bash
   cd frontend
   ```

2. Install dependencies:
   ```bash
   npm install
   ```

3. Start the Expo development server:
   ```bash
   npx expo start
   ```

## Technologies Used

- Frontend:
  - React Native with Expo
  - react-native-maps
  - expo-location
  - expo-notifications
  - Axios

- Backend:
  - Flask
  - Python
  - Pandas (for data processing)

## API Endpoints

- `GET /api/nearby-crimes?lat={latitude}&lon={longitude}&radius={radius}`
  - Returns crime data within specified radius
- `GET /api/safety-rating?lat={latitude}&lon={longitude}`
  - Returns safety rating for the specified location

## License

MIT 