/**
 * Workout screen
 *
 * Entry point for regular workout sessions.
 * Displays the currently supported exercise and provides
 * access to the sensor connection screen.
 *
 * The current prototype supports one set of bicep curls
 * with manually controlled recording.
 */

import { Text, View, Pressable, StyleSheet } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useRouter } from 'expo-router';
import { Ionicons } from '@expo/vector-icons';

export default function IntermediateWorkout() {
  const router = useRouter();

  return (
    <SafeAreaView style={styles.container}>

      {/* Screen title and introduction */}
      <Text style={styles.title}>Workout – Intermediate</Text>

      <Text style={styles.subtitle}>
        Start a new workout session.
      </Text>

      {/* Currently supported exercise and recording configuration */}
      <View style={styles.card}>
        <Ionicons name="barbell-outline" size={32} color="#2563eb" />

        <Text style={styles.exerciseTitle}>Bicep curls</Text>

        <Text style={styles.description}>
          1 set · Self-paced repetitions
        </Text>

        <Text style={styles.description}>
          Manual recording stop
        </Text>
      </View>

      {/* Navigate to the shared sensor connection screen.
          The workout mode distinguishes regular workout sessions
          from baseline measurement sessions. */}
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

// Screen styling
const styles = StyleSheet.create({

  // Main screen layout
  container: {
    flex: 1,
    padding: 24,
    backgroundColor: '#ffffff',
  },

  // Screen title and introductory text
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

  // Exercise information card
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

  // Primary action – connect sensors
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