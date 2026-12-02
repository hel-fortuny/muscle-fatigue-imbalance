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

    const { sessionId } = useLocalSearchParams<{
        sessionId: string;
    }>();

    const [analysisComplete, setAnalysisComplete] = useState(false);
    const [error, setError] = useState('');

    useEffect(() => {
        let cancelled = false;

        async function runAnalysis() {
            if (!sessionId) {
                setError('No session ID found.');
                return;
            }

            try {
                await completeSession(sessionId);

                while (!cancelled) {
                    const response = await getResults(sessionId);

                    if (cancelled) return;

                    if (response.status === 'done') {
                        console.log('Analysis results:', response.results);

                        saveBaselineResults(response.results);

                        router.replace({
                            pathname: '/baseline-results',
                            params: { sessionId },
                        });

                        return;
                    }

                    console.log('Analysis still processing...');

                    await new Promise(resolve =>
                        setTimeout(resolve, 1000)
                    );
                }

            } catch {
                if (!cancelled) {
                    setError('Could not analyse session.');
                }
            }
        }

        void runAnalysis();

        return () => {
            cancelled = true;
        };

    }, [sessionId]);

    return (
        <SafeAreaView style={styles.container}>
            <View style={styles.content}>

                {error !== '' ? (
                    <>
                        <Text style={styles.title}>
                            Analysis failed
                        </Text>

                        <Text style={styles.error}>
                            {error}
                        </Text>
                    </>
                ) : analysisComplete ? (
                    <>
                        <Text style={styles.title}>
                            Analysis complete!
                        </Text>

                        <Text style={styles.description}>
                            Your baseline results are ready.
                        </Text>
                    </>
                ) : (
                    <>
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

                {__DEV__ && (
                    <Text style={styles.sessionId}>
                        Session ID: {sessionId}
                    </Text>
                )}

            </View>
        </SafeAreaView>
    );
}

const styles = StyleSheet.create({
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
    error: {
        fontSize: 16,
        color: '#B91C1C',
        textAlign: 'center',
    },
    sessionId: {
        fontSize: 12,
        color: '#888888',
        textAlign: 'center',
    },
});