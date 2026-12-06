/**
 * Home screen
 *
 * Main entry screen of the application. Named index.tsx
 * because Expo Router uses it as the default route.
 *
 * Loads the locally stored user profile and redirects
 * users who have not completed onboarding to the welcome screen.
 *
 * The available actions depend on whether the user has
 * completed the baseline measurements.
 */

import { getUser, UserProfile } from '@/services/userStorage';
import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useState } from 'react';
import { Pressable, StyleSheet, Text } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

export default function HomeScreen() {
  const router = useRouter();

  // User profile and loading state
  const [loading, setLoading] = useState(true);
  const [user, setUser] = useState<UserProfile | null>(null);

  // Reload the user profile whenever the Home screen gains focus.
  // This ensures that changes to the profile or baseline status
  // are reflected when returning from another screen.
  useFocusEffect(
    useCallback(() => {
      async function checkUser() {
        try {
          const savedUser = await getUser();

          // Redirect users who have not completed onboarding
          if (!savedUser || !savedUser.profileCompleted) {
            router.replace('/welcome');
          } else {
            // Load the completed user profile
            setUser(savedUser);
            setLoading(false);
          }
        } catch (error) {
          // Redirect to onboarding if the profile cannot be loaded
          console.error(error);
          router.replace('/welcome');
        }
      }

      checkUser();
    }, [router])
  );

  // Wait until the user profile has been loaded before rendering
  if (loading || !user) {
    return null;
  }

  return (
    <SafeAreaView style={styles.container}>

      {/* Application title and introduction */}
      <Text style={styles.title}>Muscle App</Text>

      <Text style={styles.subtitle}>
        Track your muscle activity and improve your training.
      </Text>

      {/* Display available actions based on baseline completion */}
      {user.baselineCompleted ? (
        <>
          {/* Baseline has been completed */}
          <Text style={styles.baselineStatus}>
            Baseline completed
          </Text>

          {/* Navigate to workout selection */}
          <Pressable
            style={styles.button}
            onPress={() => router.push('/workout')}
          >
            <Text style={styles.buttonText}>
              Start workout
            </Text>
          </Pressable>

          {/* Allow the user to repeat baseline measurements */}
          <Pressable
            onPress={() => router.push('/baseline-intro')}
          >
            <Text style={styles.secondaryButtonText}>
              Repeat baseline
            </Text>
          </Pressable>
        </>
      ) : (
        <>
          {/* Baseline has not yet been completed */}
          <Text style={styles.baselineStatus}>
            Complete your baseline before your first workout.
          </Text>

          {/* Navigate to the baseline introduction */}
          <Pressable
            style={styles.button}
            onPress={() => router.push('/baseline-intro')}
          >
            <Text style={styles.buttonText}>
              Start baseline
            </Text>
          </Pressable>
        </>
      )}
    </SafeAreaView>
  );
}

// Screen styling
const styles = StyleSheet.create({

  // Main screen layout
  container: {
    flex: 1,
    backgroundColor: '#F5F5F5',
    justifyContent: 'center',
    alignItems: 'center',
    padding: 24,
  },

  // Application title and introductory text
  title: {
    fontSize: 32,
    fontWeight: 'bold',
    color: '#222222',
  },
  subtitle: {
    fontSize: 16,
    color: '#666666',
    textAlign: 'center',
    marginTop: 12,
    marginBottom: 32,
  },

  // Primary action button
  button: {
    backgroundColor: '#3659E3',
    paddingVertical: 16,
    paddingHorizontal: 32,
    borderRadius: 12,
  },
  buttonText: {
    color: '#FFFFFF',
    fontSize: 16,
    fontWeight: 'bold',
  },

  // Baseline completion status
  baselineStatus: {
    fontSize: 16,
    color: '#666666',
    textAlign: 'center',
    marginBottom: 20,
  },

  // Secondary action – repeat baseline
  secondaryButtonText: {
    fontSize: 14,
    color: '#3659E3',
    fontWeight: '600',
    marginTop: 20,
  },
});