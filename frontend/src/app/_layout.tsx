import { Stack } from 'expo-router';

export default function RootLayout() {
  return (
    <Stack screenOptions={{ headerShown: false }}>
      <Stack.Screen name="(onboarding)" />
      <Stack.Screen name="(baseline)" />
      <Stack.Screen name="(workout)" />
      <Stack.Screen name="(tabs)" />
      <Stack.Screen name="connect-sensors" />
    </Stack>
  );
}