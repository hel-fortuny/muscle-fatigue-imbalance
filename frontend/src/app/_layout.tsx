/**
 * Root layout
 *
 * Defines the main navigation structure of the application
 * using Expo Router. All screens use custom headers instead
 * of the default navigation header.
 */

import { Stack } from 'expo-router';

export default function RootLayout() {
  return (
    <Stack screenOptions={{ headerShown: false }}>
      {/* User onboarding and registration */}
      <Stack.Screen name="(onboarding)" />

      {/* Baseline measurements and analysis */}
      <Stack.Screen name="(baseline)" />

      {/* Workout recording flow */}
      <Stack.Screen name="(workout)" />

      {/* Main application with bottom tab navigation */}
      <Stack.Screen name="(tabs)" />

      {/* Shared sensor connection screen for baseline and workout */}
      <Stack.Screen name="connect-sensors" />
    </Stack>
  );
}