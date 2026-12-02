import { Text } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

export default function ProgressScreen() {
  return (
    <SafeAreaView style={{ flex: 1, padding: 24 }}>
      <Text>Progress</Text>
    </SafeAreaView>
  );
}