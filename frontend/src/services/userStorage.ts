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
  baselineSessionId?: string;
  baselineCompletedAt?: string;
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
// Preserve the personal information and store the session identifier
// together with the completion timestamp.
export async function markBaselineCompleted(sessionId: string) {
  const user = await getUser();

  if (!user) {
    throw new Error('No user profile found.');
  }

  await saveUser({
    ...user,
    baselineCompleted: true,
    baselineSessionId: sessionId,
    baselineCompletedAt: new Date().toISOString(),
  });
}