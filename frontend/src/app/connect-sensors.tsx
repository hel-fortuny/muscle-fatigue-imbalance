import {
    connectSensors,
    disconnectSensors,
    createSession,
    DEMO_MODE,
    SIMULATE_SENSORS,
    getSensorStatus,
    createRealSession
} from '@/services/api';
import { getUser } from '@/services/userStorage';
import { Ionicons } from '@expo/vector-icons';
import { useRouter, useLocalSearchParams } from 'expo-router';
import { useState, useEffect } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

export default function ConnectSensorsScreen() {
    const router = useRouter();
    const { mode } = useLocalSearchParams<{ mode?: string }>();

    const isWorkout = mode === 'workout';

    const [emgConnected, setEmgConnected] = useState(false);
    const [imuConnected, setImuConnected] = useState(false);
    const [imuCount, setImuCount] = useState(0);
    const [imuExpected, setImuExpected] = useState(4);
    const [imuSensors, setImuSensors] = useState<{
        serial: string;
        position: string;
        state: string;
        usable: boolean;
    }[]>([]);
    const [connecting, setConnecting] = useState(false);
    const [error, setError] = useState('');
    const [creatingSession, setCreatingSession] = useState(false);
    const [disconnecting, setDisconnecting] = useState(false);
    const [pollingEnabled, setPollingEnabled] = useState(false);

    useEffect(() => {
        if (
            SIMULATE_SENSORS ||
            !pollingEnabled ||
            connecting ||
            disconnecting ||
            creatingSession
        ) {
            return;
        }

        let cancelled = false;
        let checking = false;

        const checkSensors = async () => {
            if (checking) return;

            checking = true;

            try {
                const status = await getSensorStatus();

                if (cancelled) return;

                setImuConnected(status.imuConnected);
                setImuCount(status.imuCount);
                setImuExpected(status.imuExpected);
                setImuSensors(status.imuSensors);

            } catch (error) {
                if (!cancelled) {
                    setImuConnected(false);
                    setImuCount(0);
                    setImuSensors([]);
                }
            } finally {
                checking = false;
            }
        };

        const interval = setInterval(checkSensors, 2000);

        return () => {
            cancelled = true;
            clearInterval(interval);
        };

    }, [
        pollingEnabled,
        connecting,
        disconnecting,
        creatingSession
    ]);

    const allConnected = emgConnected && imuConnected;

    async function handleExit() {
        if (connecting || creatingSession || disconnecting) return;

        setDisconnecting(true);
        setError('');

        try {
            await disconnectSensors();
            setPollingEnabled(false);
            setEmgConnected(false);
            setImuConnected(false);
            setImuCount(0);
            setImuSensors([]);

            if (router.canDismiss()) {
                router.dismissAll();
            }

            router.replace(isWorkout ? '/workout' : '/');

        } catch {
            setError('Could not disconnect sensors. Please try again.');

        } finally {
            setDisconnecting(false);
        }
    }

    async function handleConnect() {
        setConnecting(true);
        setPollingEnabled(false);
        setError('');
        setEmgConnected(false);
        setImuConnected(false);
        setImuCount(0);
        setImuSensors([]);

        try {
            const status = await connectSensors();

            setEmgConnected(status.emgConnected);
            setImuConnected(status.imuConnected);
            setImuCount(status.imuCount);
            setImuExpected(status.imuExpected);
            setImuSensors(status.imuSensors);
            setPollingEnabled(true);

            if (!status.emgConnected || !status.imuConnected) {
                setError('Not all sensors could be connected.');
            }

        } catch {
            setError('Could not connect sensors. Please try again.');

        } finally {
            setConnecting(false);
        }
    }

    async function handleStartSession() {
        if (!allConnected || connecting || creatingSession || disconnecting) return;

        setCreatingSession(true);
        setError('');

        try {
            const user = await getUser();

            if (!user || !user.userId) {
                throw new Error('No user profile found.');
            }

            const response = isWorkout
                ? await createRealSession(user.userId)
                : await createSession(user.userId);

            setPollingEnabled(false);

            router.push({
                pathname: isWorkout
                    ? '/workout-session'
                    : '/baseline-session',
                params: {
                    sessionId: response.session_id,
                },
            });

        } catch (error) {
            setError(
                error instanceof Error
                    ? error.message
                    : 'Could not create session. Please try again.'
            );
        } finally {
            setCreatingSession(false);
        }
    }

    async function handleDebugAnalysis() {
        if (!__DEV__ || !DEMO_MODE || isWorkout || connecting || creatingSession || disconnecting) {
            return;
        }

        setCreatingSession(true);
        setError('');

        try {
            const user = await getUser();

            if (!user || !user.userId) {
                throw new Error('No user profile found.');
            }

            const response = await createSession(user.userId);

            setPollingEnabled(false);

            router.push({
                pathname: '/baseline-analysis',
                params: {
                    sessionId: response.session_id,
                },
            });

        } catch {
            setError('Could not create demo session.');
        } finally {
            setCreatingSession(false);
        }
    }

    return (
        <SafeAreaView style={styles.container}>
            <View style={styles.content}>

                <Text style={styles.title}>Connect sensors</Text>

                <Text style={styles.subtitle}>
                    Make sure your sensors are correctly placed
                    and connected before starting the baseline session.
                </Text>

                <View style={styles.card}>
                    <View style={styles.sensorRow}>
                        <Ionicons
                            name="pulse-outline"
                            size={30}
                            color="#3659E3"
                        />

                        <View style={styles.sensorInfo}>
                            <Text style={styles.cardTitle}>EMG</Text>
                            <Text style={styles.description}>
                                Muscle activity
                            </Text>
                        </View>

                        <View style={[
                            styles.statusDot,
                            emgConnected && styles.connectedDot
                        ]} />
                    </View>

                    <Text style={styles.statusText}>
                        {emgConnected ? 'Connection verified' : 'Not verified'}
                    </Text>

                </View>

                <View style={styles.card}>
                    <View style={styles.sensorRow}>
                        <Ionicons
                            name="navigate-outline"
                            size={30}
                            color="#3659E3"
                        />

                        <View style={styles.sensorInfo}>
                            <Text style={styles.cardTitle}>IMU</Text>
                            <Text style={styles.description}>
                                Movement tracking
                            </Text>
                        </View>

                        <View style={[
                            styles.statusDot,
                            imuConnected && styles.connectedDot
                        ]} />
                    </View>

                    <Text style={styles.statusText}>
                        {imuCount}/{imuExpected} sensors connected
                    </Text>

                    {imuSensors.map((sensor) => (
                        <View key={sensor.serial} style={styles.sensorDetailRow}>
                            <View style={[
                                styles.statusDot,
                                sensor.usable && styles.connectedDot
                            ]} />

                            <Text style={styles.sensorPosition}>
                                {sensor.position.replace(/-/g, ' ')}
                            </Text>

                            <Text style={styles.sensorState}>
                                {sensor.usable
                                    ? 'Connected'
                                    : sensor.state === 'connected'
                                        ? 'Not ready'
                                        : sensor.state.startsWith('failed')
                                            ? 'Connection failed'
                                            : sensor.state}
                            </Text>
                        </View>
                    ))}

                </View>

                <Pressable
                    style={[
                        styles.connectButton,
                        (connecting || creatingSession || disconnecting) && styles.disabledButton
                    ]}
                    disabled={connecting || creatingSession || disconnecting}
                    onPress={handleConnect}
                >
                    <Text style={styles.connectText}>
                        {connecting
                            ? 'Connecting...'
                            : allConnected
                                ? 'Reconnect sensors'
                                : 'Connect sensors'}
                    </Text>
                </Pressable>

                {error !== '' && (
                    <Text style={styles.error}>{error}</Text>
                )}
                <Text style={styles.note}>
                    {SIMULATE_SENSORS
                        ? 'Demo mode – sensor connections are simulated.'
                        : 'Real sensor connection – recordings are simulated.'}
                </Text>

                <Pressable
                    style={[
                        styles.button,
                        (!allConnected || connecting || creatingSession || disconnecting) && styles.disabledButton
                    ]}
                    disabled={!allConnected || connecting || creatingSession || disconnecting}
                    onPress={handleStartSession}
                >
                    <Text style={styles.buttonText}>
                        {creatingSession
                            ? 'Creating session...'
                            : isWorkout
                                ? 'Start workout session'
                                : 'Start baseline session'}
                    </Text>
                </Pressable>

                <Pressable
                    style={styles.backButton}
                    onPress={handleExit}
                    disabled={connecting || creatingSession || disconnecting}
                >
                    <Text style={styles.connectText}>
                        {disconnecting
                            ? 'Disconnecting...'
                            : isWorkout
                                ? 'Exit workout'
                                : 'Exit baseline'}
                    </Text>
                </Pressable>

                {__DEV__ && DEMO_MODE && !isWorkout && (
                    <Pressable
                        style={styles.debugButton}
                        onPress={handleDebugAnalysis}
                        disabled={connecting || creatingSession || disconnecting}
                    >
                        <Text style={styles.debugText}>
                            Debug: Skip to analysis
                        </Text>
                    </Pressable>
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
        padding: 24,
        width: '100%',
        maxWidth: 450,
        alignSelf: 'center',
    },
    title: {
        fontSize: 32,
        fontWeight: 'bold',
        color: '#222222',
        marginTop: 24,
    },
    subtitle: {
        fontSize: 16,
        color: '#666666',
        lineHeight: 24,
        marginTop: 12,
        marginBottom: 24,
    },
    card: {
        backgroundColor: '#FFFFFF',
        borderRadius: 16,
        padding: 20,
        marginBottom: 16,
    },
    sensorRow: {
        flexDirection: 'row',
        alignItems: 'center',
        gap: 12,
    },
    sensorInfo: {
        flex: 1,
    },
    cardTitle: {
        fontSize: 18,
        fontWeight: 'bold',
        color: '#222222',
    },
    description: {
        fontSize: 14,
        color: '#666666',
        marginTop: 4,
    },
    statusDot: {
        width: 12,
        height: 12,
        borderRadius: 6,
        backgroundColor: '#BBBBBB',
    },
    connectedDot: {
        backgroundColor: '#2E7D32',
    },
    statusText: {
        fontSize: 14,
        color: '#666666',
        marginTop: 16,
    },
    connectButton: {
        borderWidth: 1,
        borderColor: '#3659E3',
        borderRadius: 10,
        padding: 12,
        alignItems: 'center',
        marginTop: 12,
    },
    connectText: {
        color: '#3659E3',
        fontSize: 15,
        fontWeight: '600',
    },
    button: {
        backgroundColor: '#3659E3',
        borderRadius: 12,
        padding: 16,
        alignItems: 'center',
        marginTop: 16,
    },
    disabledButton: {
        backgroundColor: '#BBBBBB',
    },
    buttonText: {
        color: '#FFFFFF',
        fontSize: 16,
        fontWeight: 'bold',
    },
    note: {
        fontSize: 13,
        color: '#888888',
        textAlign: 'center',
    },
    backButton: {
        alignItems: 'center',
        padding: 16,
    },
    error: {
        color: '#C62828',
        fontSize: 14,
        textAlign: 'center',
        marginTop: 12,
    },
    debugButton: {
        borderWidth: 1,
        borderStyle: 'dashed',
        borderColor: '#999999',
        borderRadius: 10,
        padding: 12,
        alignItems: 'center',
        marginTop: 16,
    },
    debugText: {
        fontSize: 14,
        color: '#888888',
        fontWeight: '600',
    },
    sensorDetailRow: {
        flexDirection: 'row',
        alignItems: 'center',
        gap: 10,
        marginTop: 12,
    },

    sensorPosition: {
        flex: 1,
        fontSize: 14,
        color: '#444444',
        textTransform: 'capitalize',
    },

    sensorState: {
        fontSize: 13,
        color: '#666666',
        textTransform: 'capitalize',
    },
});