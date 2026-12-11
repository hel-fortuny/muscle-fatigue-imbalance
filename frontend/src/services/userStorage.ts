/**
 * Local user profile storage
 *
 * Manages persistent storage of the user profile using AsyncStorage.
 *
 * Stores personal information, training experience, onboarding
 * status and baseline completion status.
 *
 * The stored profile allows the application to restore the user's
 * information and determine which features should be available
 * when the application is reopened.
 *
 * This is a local storage solution for the current prototype.
 * Server-side user management and authentication are not yet
 * implemented.
 */

import AsyncStorage from '@react-native-async-storage/async-storage';

// ==================================================
// USER PROFILE DATA STRUCTURE
// ==================================================

export type UserProfile = {
  // User identifier
  userId: string;

  // Personal information
  firstName: string;
  lastName: string;
  email: string;
  age: number;
  height: number;
  weight: number;

  // Training experience
  experience: 'Beginner' | 'Intermediate';

  // Onboarding completion status
  profileCompleted: boolean;

  // Optional baseline information, added after baseline completion
  baselineCompleted?: boolean;
  baselineSkipped?: boolean;
  baselineSessionId?: string;
  baselineCompletedAt?: string;

  // Temporary baseline bypass for development and testing.
  // Must never grant access in production builds.
  debugBaselineBypass?: boolean;
};

// Storage key used to identify the user profile in AsyncStorage
const USER_KEY = 'userProfile';

// ==================================================
// USER PROFILE STORAGE
// ==================================================

// Save or update the user profile in persistent local storage.
// AsyncStorage stores strings, so the profile is converted to JSON.
export async function saveUser(profile: UserProfile) {
  await AsyncStorage.setItem(USER_KEY, JSON.stringify(profile));
}

// Retrieve the stored user profile.
// Returns null if no profile has been saved.
export async function getUser(): Promise<UserProfile | null> {
  const data = await AsyncStorage.getItem(USER_KEY);
  return data ? JSON.parse(data) : null;
}

// Remove the locally stored user profile.
// Used when the user logs out of the application.
export async function removeUser() {
  await AsyncStorage.removeItem(USER_KEY);
}

// ==================================================
// BASELINE COMPLETION STATUS
// ==================================================

// Update the existing user profile after a completed baseline session.
// Store the session identifier and completion timestamp.
export async function markBaselineCompleted(sessionId: string) {

  // Retrieve the currently stored user profile.
  const user = await getUser();

  if (!user) {
    throw new Error('No user profile found.');
  }

  // Preserve existing profile information and update
  // the baseline completion status.
  await saveUser({
    ...user,
    baselineCompleted: true,

    // Reset any previous baseline skip or debug bypass.
    baselineSkipped: false,
    debugBaselineBypass: false,

    // Store the session identifier and completion timestamp.
    baselineSessionId: sessionId,
    baselineCompletedAt: new Date().toISOString(),
  });
}


// ==================================================
// BASELINE SKIP STATUS
// ==================================================

// Allow Beginner users to continue without a personal baseline.
// Store the decision locally so it persists between app launches.
export async function skipBaseline() {

  // Retrieve the currently stored user profile.
  const user = await getUser();

  // Prevent updates if no user profile exists.
  if (!user) {
    throw new Error('No user profile found.');
  }

  // Only Beginner users are allowed to skip the baseline.
  if (user.experience !== 'Beginner') {
    throw new Error('Only Beginner users can skip the baseline.');
  }

  // Preserve existing profile information and save
  // the user's decision to skip the baseline.
  await saveUser({
    ...user,
    baselineSkipped: true,
  });

  // TODO: Integrate backend support for workouts without
  // a completed personal baseline.
}

// ==================================================
// DEBUG BASELINE BYPASS
// ==================================================

// Allow Intermediate users to bypass the personal baseline
// temporarily during development and testing.
// This does not mark the personal baseline as completed.
export async function skipBaselineDebug() {

  // Prevent the debug bypass from being used in production.
  if (!__DEV__) {
    throw new Error('Debug bypass is only available in development.');
  }

  // Retrieve the currently stored user profile.
  const user = await getUser();

  if (!user) {
    throw new Error('No user profile found.');
  }

  // Only Intermediate users require the debug bypass.
  // Beginner users can use the regular baseline skip option.
  if (user.experience !== 'Intermediate') {
    throw new Error('Debug bypass is only available for Intermediate users.');
  }

  // Preserve the existing profile and enable temporary access
  // without changing the actual baseline completion status.
  await saveUser({
    ...user,
    debugBaselineBypass: true,
  });
}