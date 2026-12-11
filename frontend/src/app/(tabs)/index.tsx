/**
 * Home route
 *
 * Loads the stored user profile and renders the
 * appropriate home screen based on training experience.
 */

import BeginnerHome from '@/components/beginner/Home';
import IntermediateHome from '@/components/intermediate/Home';
import { getUser, UserProfile } from '@/services/userStorage';
import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useState } from 'react';

export default function HomeScreen() {
  const router = useRouter();

  const [loading, setLoading] = useState(true);
  const [user, setUser] = useState<UserProfile | null>(null);

  // Reload the profile whenever the Home screen gains focus.
  useFocusEffect(
    useCallback(() => {
      async function checkUser() {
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

      checkUser();
    }, [router])
  );

  if (loading || !user) {
    return null;
  }

  // Select the home screen based on training experience.
  if (user.experience === 'Beginner') {
    return <BeginnerHome user={user} />;
  }

  return <IntermediateHome user={user} />;
}