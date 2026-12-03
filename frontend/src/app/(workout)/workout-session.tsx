import { useState, useEffect } from 'react';
import {
    Text,
    View,
    TextInput,
    Pressable,
    StyleSheet,
    ScrollView
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useLocalSearchParams } from 'expo-router';
import { Ionicons } from '@expo/vector-icons';
import { startRealRecording, getRecordingStatus, stopRealRecording } from '@/services/api';

export default function WorkoutSessionScreen() {
    const { sessionId } = useLocalSearchParams<{
        sessionId: string;
    }>();

    const [weight, setWeight] = useState('');
    const [recordingState, setRecordingState] = useState<
        'idle' | 'preparing' | 'recording' | 'stopping' | 'completed' | 'error'
    >('idle');

    const [elapsedSeconds, setElapsedSeconds] = useState(0);
    const [error, setError] = useState('');
    const [statusMessage, setStatusMessage] = useState('');
    const [qualityMessage, setQualityMessage] = useState('');
    const [qualityIssues, setQualityIssues] = useState<string[]>([]);
    const [needsCleanup, setNeedsCleanup] = useState(false);

    async function handleStartRecording() {
        if (recordingState !== 'idle') return;

        const weightKg = Number(weight.replace(',', '.'));

        if (!weight.trim() || !Number.isFinite(weightKg) ||
            weightKg <= 0 || weightKg > 100) {
            setError('Please enter a valid weight.');
            return;
        }

        if (!sessionId) {
            setError('Session ID is missing.');
            return;
        }

        setError('');
        setElapsedSeconds(0);
        setRecordingState('preparing');

        try {
            await startRealRecording(
                sessionId,
                'SET_1',
                weightKg
            );
            setNeedsCleanup(true);
        } catch (error) {
            setRecordingState('error');
            setError(
                error instanceof Error
                    ? error.message
                    : 'Could not start recording.'
            );
        }
    }

    async function handleStopRecording() {
        if (
            !needsCleanup ||
            recordingState === 'stopping'
        ) return;

        setRecordingState('stopping');
        setError('');

        try {
            const result = await stopRealRecording();
            setNeedsCleanup(false);

            console.log('Recording result:', result);

            setElapsedSeconds(result.duration_s);
            setQualityMessage(result.quality.message);
            setQualityIssues(result.quality.issues);

            if (
                result.status === 'ok' &&
                result.quality.status === 'OK'
            ) {
                setRecordingState('completed');
            } else {
                setRecordingState('error');
                setError('Recording did not pass the quality check.');
            }
        } catch (error) {
            setRecordingState('error');

            setError(
                error instanceof Error
                    ? error.message
                    : 'Could not stop recording.'
            );
        }
    }

    useEffect(() => {
        if (
            recordingState !== 'preparing' &&
            recordingState !== 'recording'
        ) return;

        let cancelled = false;
        let checking = false;

        async function checkStatus() {
            if (checking) return;

            checking = true;

            try {
                const status = await getRecordingStatus();

                if (cancelled) return;

                setStatusMessage(status.message);

                if (status.session_id !== sessionId) return;

                if (status.state === 'recording') {
                    setRecordingState('recording');
                    setElapsedSeconds(status.elapsed_s);
                }

                if (status.state === 'error') {
                    setRecordingState('error');
                    setError(
                        status.error?.message ||
                        status.message ||
                        'Recording failed.'
                    );
                }
            } catch {
                if (!cancelled) {
                    setStatusMessage(
                        'Could not retrieve recording status. Retrying...'
                    );
                }
            } finally {
                checking = false;
            }
        }

        const interval = setInterval(checkStatus, 1000);

        return () => {
            cancelled = true;
            clearInterval(interval);
        };
    }, [recordingState, sessionId]);

    const minutes = Math.floor(elapsedSeconds / 60);
    const seconds = Math.floor(elapsedSeconds % 60);

    const formattedTime =
        `${String(minutes).padStart(2, '0')}:` +
        `${String(seconds).padStart(2, '0')}`;

    return (
        <SafeAreaView style={styles.container}>
            <ScrollView showsVerticalScrollIndicator={true}>

                <Text style={styles.title}>Workout session</Text>
                <Text style={styles.subtitle}>Set 1 of 1</Text>

                <View style={styles.card}>
                    <Ionicons
                        name="barbell-outline"
                        size={48}
                        color="#222"
                    />

                    <Text style={styles.exerciseTitle}>
                        Bicep curls
                    </Text>

                    <Text style={styles.description}>
                        Both arms · Self-paced repetitions
                    </Text>

                    <Text style={styles.label}>
                        Weight per dumbbell (kg)
                    </Text>

                    <TextInput
                        style={styles.input}
                        value={weight}
                        onChangeText={setWeight}
                        keyboardType="decimal-pad"
                        placeholder="Enter weight"
                        editable={recordingState === 'idle'}
                    />
                </View>

                <View style={styles.timerContainer}>
                    <Text style={styles.timer}>
                        {formattedTime}
                    </Text>

                    <Text style={styles.description}>
                        {recordingState === 'preparing'
                            ? 'Preparing sensors...'
                            : recordingState === 'recording'
                                ? 'Recording · Start exercising'
                                : recordingState === 'stopping'
                                    ? 'Checking recording quality...'
                                    : recordingState === 'completed'
                                        ? 'Recording completed'
                                        : 'Recording time'}
                    </Text>

                    {recordingState === 'preparing' && (
                        <Text style={styles.description}>
                            {statusMessage}
                        </Text>
                    )}
                </View>

                {recordingState === 'idle' && (
                    <Pressable
                        style={styles.button}
                        onPress={handleStartRecording}
                    >
                        <Text style={styles.buttonText}>
                            Start recording
                        </Text>
                    </Pressable>
                )}

                {recordingState === 'preparing' && (
                    <Pressable
                        style={[
                            styles.button,
                            needsCleanup
                                ? styles.stopButton
                                : styles.disabledButton
                        ]}
                        onPress={handleStopRecording}
                        disabled={!needsCleanup}
                    >
                        <Text style={styles.buttonText}>
                            {needsCleanup
                                ? 'Cancel recording'
                                : 'Preparing sensors...'}
                        </Text>
                    </Pressable>
                )}

                {recordingState === 'recording' && (
                    <Pressable
                        style={[styles.button, styles.stopButton]}
                        onPress={handleStopRecording}
                    >
                        <Text style={styles.buttonText}>
                            Stop recording
                        </Text>
                    </Pressable>
                )}

                {recordingState === 'stopping' && (
                    <Pressable
                        style={[styles.button, styles.disabledButton]}
                        disabled
                    >
                        <Text style={styles.buttonText}>
                            Stopping recording...
                        </Text>
                    </Pressable>
                )}

                {recordingState === 'error' && needsCleanup && (
                    <Pressable
                        style={[styles.button, styles.stopButton]}
                        onPress={handleStopRecording}
                    >
                        <Text style={styles.buttonText}>
                            Stop and close recording
                        </Text>
                    </Pressable>
                )}

                {error !== '' && (
                    <Text style={styles.errorText}>
                        {error}
                    </Text>
                )}

                {qualityMessage !== '' && (
                    <View style={styles.qualityCard}>
                        <Text style={styles.exerciseTitle}>
                            Recording quality
                        </Text>

                        <Text style={styles.description}>
                            {qualityMessage}
                        </Text>

                        {qualityIssues.map((issue, index) => (
                            <Text key={index} style={styles.errorText}>
                                {issue}
                            </Text>
                        ))}
                    </View>
                )}
            </ScrollView>
        </SafeAreaView>
    );
}

const styles = StyleSheet.create({
    container: {
        flex: 1,
        backgroundColor: '#fff',
        padding: 24,
    },
    title: {
        fontSize: 28,
        fontWeight: '700',
        color: '#222',
    },
    subtitle: {
        fontSize: 16,
        color: '#777',
        marginTop: 6,
        marginBottom: 24,
    },
    card: {
        backgroundColor: '#F5F5F5',
        borderRadius: 20,
        padding: 24,
        alignItems: 'center',
    },
    exerciseTitle: {
        fontSize: 24,
        fontWeight: '600',
        marginTop: 12,
    },
    description: {
        fontSize: 15,
        color: '#777',
        marginTop: 6,
    },
    label: {
        fontSize: 15,
        fontWeight: '500',
        marginTop: 24,
        marginBottom: 10,
    },
    input: {
        backgroundColor: '#fff',
        borderWidth: 1,
        borderColor: '#DDD',
        borderRadius: 12,
        padding: 14,
        fontSize: 18,
        width: '100%',
        textAlign: 'center',
    },
    timerContainer: {
        alignItems: 'center',
        marginVertical: 36,
    },
    timer: {
        fontSize: 52,
        fontWeight: '600',
        fontVariant: ['tabular-nums'],
    },
    button: {
        backgroundColor: '#222',
        borderRadius: 14,
        padding: 18,
        alignItems: 'center',
    },
    buttonText: {
        color: '#fff',
        fontSize: 17,
        fontWeight: '600',
    },
    disabledButton: {
        opacity: 0.5,
    },
    stopButton: {
        backgroundColor: '#C62828',
    },
    errorText: {
        color: '#C62828',
        fontSize: 14,
        marginTop: 12,
        textAlign: 'center',
    },
    qualityCard: {
        backgroundColor: '#F5F5F5',
        borderRadius: 16,
        padding: 20,
        marginTop: 20,
    },
});