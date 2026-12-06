/**
 * Baseline layout
 *
 * Provides stack navigation for the baseline measurement flow,
 * including introduction, recording, completion, analysis
 * and results screens.
 *
 * Default navigation headers are hidden because the screens
 * manage their own navigation controls.
 */

import { Stack } from 'expo-router';

export default function BaselineLayout() {
    return (
        <Stack screenOptions={{ headerShown: false }} />
    );
}