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
import { useLocalSearchParams, useRouter } from 'expo-router';
import { Ionicons } from '@expo/vector-icons';
import { startRealRecording, getRecordingStatus, stopRealRecording, getSensorStatus, connectSensors } from '@/services/api';

export default function WorkoutSessionScreen() {
    const { sessionId } = useLocalSearchParams<{
        sessionId: string;
    }>();
    const router = useRouter();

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
    const [reconnecting, setReconnecting] = useState(false);
    const [reconnectRequired, setReconnectRequired] = useState(false);

    // Check whether the recorder needs a manual restart
    const restartRequired = qualityIssues.some(
        issue => issue.includes('Restart the recorder')
    ) || error.includes('Restart the recorder');

    // Leave the workout when no recording is active
    function handleExitWorkout() {
        if (
            needsCleanup ||
            reconnecting ||
            recordingState === 'preparing' ||
            recordingState === 'recording' ||
            recordingState === 'stopping'
        ) return;

        router.dismissAll();
        router.replace('/(tabs)/workout');
    }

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

        // Reset recording information
        setError('');
        setStatusMessage('');
        setQualityMessage('');
        setQualityIssues([]);
        setElapsedSeconds(0);
        setRecordingState('preparing');

        try {
            // Verify sensor connections before starting
            const sensors = await getSensorStatus();

            // Check if reconnection is required
            setReconnectRequired(
                !sensors.emg.connected || !sensors.imuConnected
            );

            if (!sensors.emg.connected) {
                throw new Error(
                    'EMG is disconnected. Please reconnect the PLUX hub.'
                );
            }

            if (!sensors.imuConnected) {
                throw new Error(
                    `Only ${sensors.imuCount} of ${sensors.imuExpected} IMU sensors are connected. Please reconnect the sensors.`
                );
            }

            // Start recording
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

    // Reconnect sensors after a failed recording
    async function handleReconnectSensors() {
        if (needsCleanup || reconnecting ||
            recordingState !== 'error') return;

        setReconnecting(true);
        setError('');
        setStatusMessage('');

        try {
            const sensors = await connectSensors();

            if (!sensors.emg.connected || !sensors.imuConnected) {
                throw new Error(
                    'Not all sensors could be reconnected. Please check the sensors and try again.'
                );
            }

            setReconnectRequired(false);
            setStatusMessage(
                'All sensors connected. Ready to retry.'
            );

        } catch (error) {
            setError(
                error instanceof Error
                    ? error.message
                    : 'Could not reconnect sensors.'
            );
        } finally {
            setReconnecting(false);
        }
    }

    // Reset the workout screen for another recording
    function handleRetryRecording() {
        if (needsCleanup || recordingState !== 'error') return;

        setError('');
        setStatusMessage('');
        setQualityMessage('');
        setQualityIssues([]);
        setElapsedSeconds(0);
        setRecordingState('idle');
    }


    async function handleStopRecording() {
        if (
            !needsCleanup ||
            recordingState === 'stopping'
        ) return;

        setRecordingState('stopping');
        setStatusMessage('');
        setError('');

        try {
            const result = await stopRealRecording();
            setNeedsCleanup(false);

            console.log('Recording result:', result);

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

    // Check sensor connections after a failed recording
    useEffect(() => {
        if (
            recordingState !== 'error' ||
            needsCleanup ||
            restartRequired ||
            reconnecting
        ) return;

        let cancelled = false;

        async function checkConnections() {
            try {
                const sensors = await getSensorStatus();

                if (!cancelled) {
                    setReconnectRequired(
                        !sensors.emg.connected ||
                        !sensors.imuConnected
                    );
                }
            } catch {
                if (!cancelled) {
                    setStatusMessage(
                        'Could not verify sensor connections.'
                    );
                }
            }
        }

        checkConnections();

        return () => {
            cancelled = true;
        };
    }, [recordingState, needsCleanup, restartRequired, reconnecting]);


    // ==================================================
    // RECORDING STATUS POLLING (EVERY SECOND)
    // ==================================================

    useEffect(() => {
        if (
            !needsCleanup ||
            (
                recordingState !== 'preparing' &&
                recordingState !== 'recording'
            )
        ) return;

        let cancelled = false;
        let checking = false;

        async function checkStatus() {
            if (checking) return;

            checking = true;

            try {
                const status = await getRecordingStatus();

                if (cancelled) return;

                // Only process status updates for the current session
                if (status.session_id !== sessionId) return;
                setStatusMessage(status.message);

                if (status.state === 'recording') {
                    setRecordingState('recording');
                    setElapsedSeconds(status.elapsed_s);
                }

                // Handle recording errors reported by the backend
                if (status.state === 'error') {
                    setRecordingState('error');
                    setError(
                        status.error ||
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

        // Check immediately, then poll every second
        checkStatus();
        const interval = setInterval(checkStatus, 1000);

        return () => {
            cancelled = true;
            clearInterval(interval);
        };
    }, [recordingState, sessionId, needsCleanup]);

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

                {/* RECORDING TIMER AND STATUS */}
                <View style={styles.timerContainer}>

                    <Text style={styles.timer}>
                        {formattedTime}
                    </Text>

                    {recordingState === 'idle' && (
                        <Text style={styles.description}>
                            Ready to start recording
                        </Text>
                    )}

                    {recordingState === 'preparing' && (
                        <>
                            <Text style={styles.getReadyText}>
                                Get ready...
                            </Text>

                            <Text style={styles.description}>
                                {statusMessage || 'Preparing sensors...'}
                            </Text>
                        </>
                    )}

                    {recordingState === 'recording' && (
                        <>
                            <Text style={styles.goText}>
                                Go!
                            </Text>

                            <Text style={styles.description}>
                                Recording in progress
                            </Text>
                        </>
                    )}

                    {recordingState === 'stopping' && (
                        <Text style={styles.description}>
                            Saving and checking recording quality...
                        </Text>
                    )}

                    {recordingState === 'completed' && (
                        <Text style={styles.goText}>
                            Recording completed
                        </Text>
                    )}

                    {recordingState === 'error' && (
                        <Text style={styles.description}>
                            {reconnecting
                                ? 'Establishing sensor connections...'
                                : restartRequired
                                    ? 'Recorder restart required'
                                    : reconnectRequired
                                        ? 'Sensor connection required'
                                        : 'Recording unsuccessful'}
                        </Text>
                    )}

                </View>
                {/* END RECORDING TIMER AND STATUS */}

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
                {/* Recovery options after a failed recording */}
                {recordingState === 'error' && !needsCleanup && (
                    <View>

                        {restartRequired ? (
                            <Text style={styles.errorText}>
                                Please restart the recorder before continuing.
                            </Text>
                        ) : reconnectRequired ? (
                            <Pressable
                                style={[
                                    styles.button,
                                    styles.retryButton,
                                    reconnecting && styles.disabledButton
                                ]}
                                onPress={handleReconnectSensors}
                                disabled={reconnecting}
                            >
                                <Text style={styles.buttonText}>
                                    {reconnecting
                                        ? 'Reconnecting sensors...'
                                        : 'Reconnect sensors'}
                                </Text>
                            </Pressable>
                        ) : (
                            <Pressable
                                style={[styles.button, styles.retryButton]}
                                onPress={handleRetryRecording}
                                disabled={reconnecting}
                            >
                                <Text style={styles.buttonText}>
                                    Retry recording
                                </Text>
                            </Pressable>
                        )}

                        {!!statusMessage && !restartRequired && (
                            <Text style={styles.description}>
                                {statusMessage}
                            </Text>
                        )}

                    </View>
                )}
                {/* Exit workout */}
                {!needsCleanup &&
                    !reconnecting &&
                    (recordingState === 'idle' ||
                        recordingState === 'error' ||
                        recordingState === 'completed') && (
                        <Pressable
                            style={styles.exitButton}
                            onPress={handleExitWorkout}
                        >
                            <Text style={styles.exitButtonText}>
                                Exit workout
                            </Text>
                        </Pressable>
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
    getReadyText: {
        fontSize: 24,
        fontWeight: '700',
        color: '#B7791F',
        marginTop: 12,
    },
    goText: {
        fontSize: 24,
        fontWeight: '700',
        color: '#2E7D32',
        marginTop: 12,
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
    retryButton: {
        marginTop: 20,
    },
    exitButton: {
        marginTop: 16,
        padding: 16,
        alignItems: 'center',
        borderWidth: 1,
        borderColor: '#DDD',
        borderRadius: 14,
    },
    exitButtonText: {
        color: '#555',
        fontSize: 16,
        fontWeight: '500',
    },
});