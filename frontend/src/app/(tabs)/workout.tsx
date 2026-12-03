import { Text, View, Pressable, StyleSheet } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useRouter } from 'expo-router';
import { Ionicons } from '@expo/vector-icons';

export default function WorkoutScreen() {
  const router = useRouter();
  return (
    <SafeAreaView style={styles.container}>
      <Text style={styles.title}>Workout</Text>

      <Text style={styles.subtitle}>
        Start a new workout session.
      </Text>

      <View style={styles.card}>
        <Ionicons name="barbell-outline" size={32} color="#2563eb" />

        <Text style={styles.exerciseTitle}>Bicep curls</Text>

        <Text style={styles.description}>
          1 set · 8 repetitions
        </Text>

        <Text style={styles.description}>
          Manual recording stop
        </Text>
      </View>

      <Pressable
        style={styles.button}
        onPress={() =>
          router.push({
            pathname: '/connect-sensors',
            params: { mode: 'workout' },
          })
        }
      >
        <Text style={styles.buttonText}>
          Connect sensors
        </Text>
      </Pressable>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    padding: 24,
    backgroundColor: '#ffffff',
  },
  title: {
    fontSize: 28,
    fontWeight: '700',
    marginBottom: 8,
  },
  subtitle: {
    fontSize: 16,
    color: '#64748b',
    marginBottom: 24,
  },
  card: {
    padding: 20,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: '#e2e8f0',
    backgroundColor: '#f8fafc',
    gap: 8,
    marginBottom: 24,
  },
  exerciseTitle: {
    fontSize: 20,
    fontWeight: '600',
  },
  description: {
    fontSize: 15,
    color: '#64748b',
  },
  button: {
    backgroundColor: '#2563eb',
    padding: 16,
    borderRadius: 12,
    alignItems: 'center',
  },
  buttonText: {
    color: '#ffffff',
    fontSize: 16,
    fontWeight: '600',
  },
});