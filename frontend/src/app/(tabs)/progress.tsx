/**
 * Progress route
 *
 * Loads the stored user profile and renders the
 * appropriate progress screen based on training experience.
 */

import BeginnerProgress from '@/components/beginner/Progress';
import IntermediateProgress from '@/components/intermediate/Progress';
import { getUser, UserProfile } from '@/services/userStorage';
import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useState } from 'react';

export default function ProgressScreen() {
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

      void loadUser();
    }, [router])
  );

  if (loading || !user) {
    return null;
  }

  // Select the progress screen based on training experience.
  if (user.experience === 'Beginner') {
    return <BeginnerProgress />;
  }

  return <IntermediateProgress />;
}