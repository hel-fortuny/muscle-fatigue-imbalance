/**
 * Workout results route
 *
 * Runs the backend analysis and renders the appropriate
 * results component based on the user's training experience.
 *
 * API communication, loading states, error handling and
 * navigation are shared between both experience levels.
 */

import BeginnerWorkoutResults from '@/components/beginner/WorkoutResults';
import IntermediateWorkoutResults from '@/components/intermediate/WorkoutResults';
import { analyseWorkout, WorkoutAnalysis } from '@/services/api';
import { getUser, UserProfile } from '@/services/userStorage';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useCallback, useEffect, useState } from 'react';
import {
    ActivityIndicator,
    Pressable,
    StyleSheet,
    Text,
    View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

export default function WorkoutResultsScreen() {
    const router = useRouter();

    const { sessionId } = useLocalSearchParams<{
        sessionId: string;
    }>();

    const [user, setUser] = useState<UserProfile | null>(null);
    const [analysis, setAnalysis] = useState<WorkoutAnalysis | null>(null);
    const [error, setError] = useState('');
    const [loading, setLoading] = useState(true);

    const runAnalysis = useCallback(async () => {
        if (!sessionId) {
            setError('Session ID is missing.');
            setLoading(false);
            return;
        }

        setLoading(true);
        setError('');

        try {
            const savedUser = await getUser();

            if (!savedUser || !savedUser.profileCompleted) {
                throw new Error('No completed user profile found.');
            }

            setUser(savedUser);

            const result = await analyseWorkout(sessionId);
            setAnalysis(result);

        } catch (e) {
            setError(
                e instanceof Error
                    ? e.message
                    : 'Could not analyse the workout.'
            );
        } finally {
            setLoading(false);
        }
    }, [sessionId]);

    useEffect(() => {
        void runAnalysis();
    }, [runAnalysis]);

    function returnToWorkout() {
        if (router.canDismiss()) {
            router.dismissAll();
        }

        router.replace('/(tabs)/workout');
    }

    // Shared loading screen
    if (loading) {
        return (
            <SafeAreaView style={styles.container}>
                <View style={styles.centered}>
                    <ActivityIndicator size="large" color="#222" />

                    <Text style={styles.description}>
                        Analysing your workout...
                    </Text>
                </View>
            </SafeAreaView>
        );
    }

    // Shared error screen
    if (error || !analysis || !user) {
        return (
            <SafeAreaView style={styles.container}>
                <View style={styles.centered}>

                    <Text style={styles.title}>
                        Analysis failed
                    </Text>

                    <Text style={styles.errorText}>
                        {error || 'Analysis results are unavailable.'}
                    </Text>

                    <Pressable
                        style={styles.button}
                        onPress={runAnalysis}
                    >
                        <Text style={styles.buttonText}>
                            Try again
                        </Text>
                    </Pressable>

                    <Pressable
                        style={styles.secondaryButton}
                        onPress={returnToWorkout}
                    >
                        <Text style={styles.secondaryButtonText}>
                            Back to workout
                        </Text>
                    </Pressable>

                </View>
            </SafeAreaView>
        );
    }

    // Select results presentation based on training experience.
    if (user.experience === 'Beginner') {
        return (
            <BeginnerWorkoutResults
                analysis={analysis}
                onDone={returnToWorkout}
            />
        );
    }

    return (
        <IntermediateWorkoutResults
            analysis={analysis}
            onDone={returnToWorkout}
        />
    );
}

const styles = StyleSheet.create({
    container: {
        flex: 1,
        backgroundColor: '#ffffff',
        padding: 24,
    },
    centered: {
        flex: 1,
        alignItems: 'center',
        justifyContent: 'center',
        gap: 12,
    },
    title: {
        fontSize: 28,
        fontWeight: '700',
        color: '#222222',
    },
    description: {
        fontSize: 15,
        color: '#777777',
        textAlign: 'center',
    },
    button: {
        backgroundColor: '#222222',
        borderRadius: 14,
        padding: 18,
        alignItems: 'center',
        alignSelf: 'stretch',
        marginTop: 12,
    },
    buttonText: {
        color: '#ffffff',
        fontSize: 17,
        fontWeight: '600',
    },
    secondaryButton: {
        padding: 16,
        alignItems: 'center',
    },
    secondaryButtonText: {
        color: '#555555',
        fontSize: 16,
        fontWeight: '500',
    },
    errorText: {
        color: '#C62828',
        fontSize: 14,
        textAlign: 'center',
    },
});