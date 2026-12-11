/**
 * Workout route
 *
 * Loads the stored user profile and renders the
 * appropriate workout screen based on training experience.
 */

import BeginnerWorkout from '@/components/beginner/Workout';
import IntermediateWorkout from '@/components/intermediate/Workout';
import { getUser, UserProfile } from '@/services/userStorage';
import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useState } from 'react';

export default function WorkoutScreen() {
  const router = useRouter();

  const [user, setUser] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState(true);

  // Reload the user profile whenever the screen gains focus.
  useFocusEffect(
    useCallback(() => {
      async function loadUser() {
        try {
          const savedUser = await getUser();

          if (!savedUser || !savedUser.profileCompleted) {
            router.replace('/welcome');
          } else {
            setUser(savedUser);
            setLoading(false);
          }
        } catch (error) {
          console.error(error);
          router.replace('/welcome');
        }
      }

      loadUser();
    }, [router])
  );

  // Wait until the user profile has been loaded.
  if (loading || !user) {
    return null;
  }

  // Select the workout screen based on training experience.
  if (user.experience === 'Beginner') {
    return <BeginnerWorkout />;
  }

  return <IntermediateWorkout />;
}