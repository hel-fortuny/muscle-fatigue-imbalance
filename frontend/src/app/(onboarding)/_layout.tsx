/**
 * Onboarding layout
 *
 * Provides stack navigation for the onboarding screens,
 * including welcome, registration and personal information.
 * Default navigation headers are hidden.
 */

import { Stack } from 'expo-router';

export default function OnboardingLayout() {
  return <Stack screenOptions={{ headerShown: false }} />;
}