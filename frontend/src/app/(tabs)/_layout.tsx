/**
 * Tab layout
 *
 * Provides the bottom tab navigation for the main application
 * through the shared AppTabs component.
 *
 * Controls access to the main application based on profile
 * completion, training experience and baseline status.
 *
 * A development-only bypass allows Intermediate users
 * to access the application for frontend testing.
 */

import AppTabs from '@/components/app-tabs';
import { getUser } from '@/services/userStorage';
import { Redirect, useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';
import { ActivityIndicator, StyleSheet, View } from 'react-native';


// ==================================================
// TAB LAYOUT AND ACCESS CONTROL
// ==================================================

// Ensure that users have completed the required onboarding
// steps before displaying the main application and its tabs.
export default function TabLayout() {

  // Track whether the stored profile is being checked.
  const [loading, setLoading] = useState(true);

  // Determine whether the user can access the application.
  const [access, setAccess] = useState<
    'allowed' | 'welcome' | 'baseline-choice'
  >('welcome');


  // ==================================================
  // CHECK APPLICATION ACCESS
  // ==================================================

  // Reload the stored profile whenever the layout gains focus.
  useFocusEffect(
    useCallback(() => {
      let active = true;

      async function checkAccess() {
        setLoading(true);

        try {
          // Retrieve the locally stored user profile.
          const user = await getUser();

          // Ignore the result if the layout is no longer active.
          if (!active) {
            return;
          }

          // Require a completed user profile.
          if (!user || !user.profileCompleted) {
            setAccess('welcome');
            return;
          }

          // ==================================================
          // BASELINE ACCESS REQUIREMENTS
          // ==================================================

          // A completed personal baseline grants access
          // to both experience levels.
          const hasCompletedBaseline =
            user.baselineCompleted === true;

          // Beginner users can explicitly skip their
          // personal baseline during onboarding.
          const beginnerAccess =
            user.experience === 'Beginner' &&
            user.baselineSkipped === true;

          // Intermediate users can temporarily bypass the
          // baseline requirement during frontend development.
          const debugAccess =
            __DEV__ &&
            user.experience === 'Intermediate' &&
            user.debugBaselineBypass === true;

          // Redirect users who have not fulfilled any
          // of the baseline access requirements.
          if (
            !hasCompletedBaseline &&
            !beginnerAccess &&
            !debugAccess
          ) {
            setAccess('baseline-choice');
            return;
          }

          // Allow access once all onboarding requirements are met.
          setAccess('allowed');

          // Allow access once all requirements are met.
          // Preserve the existing Intermediate flow.
          setAccess('allowed');

        } catch (error) {
          console.error('Unable to check application access:', error);

          if (active) {
            setAccess('welcome');
          }

        } finally {
          if (active) {
            setLoading(false);
          }
        }
      }

      checkAccess();

      // Prevent outdated asynchronous updates.
      return () => {
        active = false;
      };

    }, [])
  );


  // ==================================================
  // NAVIGATION
  // ==================================================

  // Do not display the tabs while checking the profile.
  if (loading) {
    return (
      <View style={styles.loadingContainer}>
        <ActivityIndicator size="large" color="#3659E3" />
      </View>
    );
  }

  // Redirect users without a completed profile.
  if (access === 'welcome') {
    return <Redirect href="/welcome" />;
  }

  // Redirect users who have not fulfilled the baseline requirements.
  if (access === 'baseline-choice') {
    return <Redirect href="/baseline-choice" />;
  }

  // Display the main application only when access is allowed.
  return <AppTabs />;
}


// ==================================================
// SCREEN STYLING
// ==================================================

const styles = StyleSheet.create({

  // Center the loading indicator while checking access.
  loadingContainer: {
    flex: 1,
    backgroundColor: '#F5F5F5',
    justifyContent: 'center',
    alignItems: 'center',
  },
});