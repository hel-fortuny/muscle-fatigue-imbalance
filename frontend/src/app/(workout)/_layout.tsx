/**
 * Workout layout
 *
 * Provides stack navigation for the workout session flow.
 *
 * Default navigation headers are hidden because the screens
 * manage their own navigation controls.
 */

import { Stack } from 'expo-router';

export default function WorkoutLayout() {
    return (
        <Stack screenOptions={{ headerShown: false }} />
    );
}