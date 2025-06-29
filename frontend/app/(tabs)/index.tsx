import { useNavigation } from 'expo-router';
import HomeScreen from '../../src/screens/HomeScreen';

export default function TabOneScreen() {
  const navigation = useNavigation();
  return <HomeScreen navigation={navigation} />;
}
