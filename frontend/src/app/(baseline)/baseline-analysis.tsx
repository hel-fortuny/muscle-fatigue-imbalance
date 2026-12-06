/**
 * Baseline analysis screen
 *
 * Initiates the baseline analysis through the API service
 * and polls for results until the analysis is complete.
 *
 * Displays a loading indicator while waiting for results
 * and provides error feedback if the analysis fails.
 *
 * Once available, the results are stored temporarily through
 * the results storage service before navigating to the results screen.
 *
 * The current API service supports a demonstration flow
 * using previously generated analysis results.
 */

import { completeSession, getResults } from '@/services/api';
import { saveBaselineResults } from '@/services/resultsStorage';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import {
    ActivityIndicator,
    StyleSheet,
    Text,
    View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

export default function BaselineAnalysisScreen() {
    const router = useRouter();

    // Retrieve the session ID from the previous screen
    const { sessionId } = useLocalSearchParams<{
        sessionId: string;
    }>();

    // Analysis error feedback
    const [error, setError] = useState('');

    // Initiate analysis when the screen is mounted
    // or when the session ID changes
    useEffect(() => {

        // Prevent further polling and navigation after unmounting
        let cancelled = false;

        async function runAnalysis() {

            // Ensure that a valid session reference is available
            if (!sessionId) {
                setError('No session ID found.');
                return;
            }

            try {
                // Request session completion through the API service
                await completeSession(sessionId);

                // Poll the API service until analysis results are available
                while (!cancelled) {
                    const response = await getResults(sessionId);

                    // Ignore responses received after leaving the screen
                    if (cancelled) return;

                    if (response.status === 'done') {
                        console.log('Analysis results:', response.results);

                        // Store the results for access by the results screen
                        saveBaselineResults(response.results);

                        // Replace the loading screen with the results screen
                        router.replace({
                            pathname: '/baseline-results',
                            params: { sessionId },
                        });

                        return;
                    }

                    console.log('Analysis still processing...');

                    // Wait one second before checking the analysis status again
                    await new Promise(resolve =>
                        setTimeout(resolve, 1000)
                    );
                }

            } catch {
                // Only update the error state if the screen is still active
                if (!cancelled) {
                    setError('Could not analyse session.');
                }
            }
        }

        void runAnalysis();

        // Stop further polling when the screen is unmounted
        return () => {
            cancelled = true;
        };

    }, [sessionId]);

    return (
        <SafeAreaView style={styles.container}>
            <View style={styles.content}>

                {/* Display either an error message or the analysis loading state */}
                {error !== '' ? (
                    <>
                        <Text style={styles.title}>
                            Analysis failed
                        </Text>

                        <Text style={styles.error}>
                            {error}
                        </Text>
                    </>
                ) : (
                    <>
                        {/* Loading indicator while waiting for analysis results */}
                        <ActivityIndicator
                            size="large"
                            color="#3659E3"
                        />

                        <Text style={styles.title}>
                            Analysing your session
                        </Text>

                        <Text style={styles.description}>
                            We are processing your muscle activity
                            and movement data to establish your
                            personal baseline.
                        </Text>

                        <Text style={styles.description}>
                            This may take a moment.
                        </Text>
                    </>
                )}

                {/* Display the session ID for development and debugging */}
                {__DEV__ && (
                    <Text style={styles.sessionId}>
                        Session ID: {sessionId}
                    </Text>
                )}

            </View>
        </SafeAreaView>
    );
}

// Screen styling
const styles = StyleSheet.create({

    // Main layout and centered content
    container: {
        flex: 1,
        backgroundColor: '#F5F5F5',
    },
    content: {
        flex: 1,
        padding: 24,
        width: '100%',
        maxWidth: 450,
        alignSelf: 'center',
        justifyContent: 'center',
        alignItems: 'center',
        gap: 20,
    },

    // Analysis title and explanatory text
    title: {
        fontSize: 28,
        fontWeight: 'bold',
        color: '#222222',
        textAlign: 'center',
    },
    description: {
        fontSize: 16,
        color: '#666666',
        textAlign: 'center',
        lineHeight: 24,
    },

    // Analysis error message
    error: {
        fontSize: 16,
        color: '#B91C1C',
        textAlign: 'center',
    },

    // Development-only session information
    sessionId: {
        fontSize: 12,
        color: '#888888',
        textAlign: 'center',
    },
});