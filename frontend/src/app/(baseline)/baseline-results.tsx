/**
 * Baseline results route
 *
 * Retrieves the baseline analysis results and user profile.
 * Selects the appropriate results component based on
 * training experience.
 *
 * Baseline completion, error handling and navigation
 * are shared between both experience levels.
 */

import BeginnerBaselineResults from '@/components/beginner/BaselineResults';
import IntermediateBaselineResults from '@/components/intermediate/BaselineResults';
import { styles } from '@/components/baseline/resultsStyles';

import { getBaselineResults } from '@/services/resultsStorage';
import {
    getUser,
    markBaselineCompleted,
    UserProfile,
} from '@/services/userStorage';
import { BaselineResults } from '@/types/baselineResults';

import { useLocalSearchParams, useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import {
    ActivityIndicator,
    Pressable,
    Text,
    View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

export default function BaselineResultsScreen() {
    const router = useRouter();

    const { sessionId } = useLocalSearchParams<{
        sessionId: string;
    }>();

    const results = getBaselineResults() as BaselineResults | null;

    // User profile and loading state
    const [user, setUser] = useState<UserProfile | null>(null);
    const [loading, setLoading] = useState(true);

    // Baseline completion state
    const [finishing, setFinishing] = useState(false);
    const [error, setError] = useState('');

    // Retrieve the user's training experience.
    useEffect(() => {
        async function loadUser() {
            try {
                const savedUser = await getUser();

                if (!savedUser || !savedUser.profileCompleted) {
                    setError('No completed user profile found.');
                    return;
                }

                setUser(savedUser);
            } catch {
                setError('Could not load user profile.');
            } finally {
                setLoading(false);
            }
        }

        void loadUser();
    }, []);

    // Clear session navigation and return to Home.
    function returnToHome() {
        if (router.canDismiss()) {
            router.dismissAll();
        }

        router.replace('/');
    }

    // Save baseline completion to the user profile.
    async function finishBaseline() {
        if (finishing) return;

        if (!sessionId) {
            setError('Session ID is missing.');
            return;
        }

        setFinishing(true);
        setError('');

        try {
            await markBaselineCompleted(sessionId);
            returnToHome();
        } catch {
            setError(
                'Could not save baseline status. Please try again.'
            );
        } finally {
            setFinishing(false);
        }
    }

    // Shared loading screen.
    if (loading) {
        return (
            <SafeAreaView style={styles.container}>
                <View style={styles.content}>
                    <ActivityIndicator size="large" />

                    <Text style={styles.description}>
                        Loading results...
                    </Text>
                </View>
            </SafeAreaView>
        );
    }

    // Shared fallback screen.
    if (!results || !user) {
        return (
            <SafeAreaView style={styles.container}>
                <View style={styles.content}>
                    <Text style={styles.title}>
                        No results available
                    </Text>

                    {!!error && (
                        <Text style={styles.description}>
                            {error}
                        </Text>
                    )}

                    <Pressable
                        style={styles.button}
                        onPress={returnToHome}
                    >
                        <Text style={styles.buttonText}>
                            Return to Home
                        </Text>
                    </Pressable>
                </View>
            </SafeAreaView>
        );
    }

    // Render results based on training experience.
    if (user.experience === 'Beginner') {
        return (
            <BeginnerBaselineResults
                results={results}
                finishing={finishing}
                error={error}
                onFinish={finishBaseline}
            />
        );
    }

    return (
        <IntermediateBaselineResults
            results={results}
            finishing={finishing}
            error={error}
            onFinish={finishBaseline}
        />
    );
}