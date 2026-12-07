/**
 * Sensor connection screen
 *
 * Shared entry point for baseline and workout sessions.
 * Displays EMG and IMU connection status and battery warnings,
 * polls the backend after a connection attempt returns successfully,
 * and creates a session once all required sensors are ready.
 * Baseline demo mode and sensor simulation are separate settings.
 */

import {
    connectSensors,
    disconnectSensors,
    createSession,
    DEMO_MODE,
    SIMULATE_SENSORS,
    getSensorStatus,
    createRealSession,
    type EMGSensor,
    type IMUSensor,
} from '@/services/api';
import { getUser } from '@/services/userStorage';
import { Ionicons } from '@expo/vector-icons';
import { useRouter, useLocalSearchParams } from 'expo-router';
import { useState, useEffect } from 'react';
import { Pressable, StyleSheet, Text, View, Alert, Platform } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

export default function ConnectSensorsScreen() {
    const router = useRouter();
    const { mode } = useLocalSearchParams<{ mode?: string }>();

    // Baseline is the default mode when no workout parameter is supplied.
    const isWorkout = mode === 'workout';

    // Latest sensor connection information
    const [emg, setEmg] = useState<EMGSensor | null>(null);
    const [imuConnected, setImuConnected] = useState(false);
    const [imuCount, setImuCount] = useState(0);
    const [imuExpected, setImuExpected] = useState(4);
    const [imuSensors, setImuSensors] = useState<IMUSensor[]>([]);

    // Request lifecycle and error feedback
    const [connecting, setConnecting] = useState(false);
    const [error, setError] = useState('');
    const [creatingSession, setCreatingSession] = useState(false);
    const [disconnecting, setDisconnecting] = useState(false);
    const [pollingEnabled, setPollingEnabled] = useState(false);

    // Poll sensor status every 2 seconds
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

        // Ignore stale responses and prevent overlapping requests.
        let cancelled = false;
        let checking = false;

        const checkSensors = async () => {
            if (checking) return;

            checking = true;

            try {
                const status = await getSensorStatus();

                if (cancelled) return;

                setEmg(status.emg);
                setImuConnected(status.imuConnected);
                setImuCount(status.imuCount);
                setImuExpected(status.imuExpected);
                setImuSensors(status.imuSensors);

            } catch {
                // Connection status is unknown when polling fails.
                if (!cancelled) {
                    setEmg(null);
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

    // Overall connection status
    const emgConnected = emg?.connected === true;
    const allConnected = emgConnected && imuConnected;

    // Attempt to disconnect before leaving. If the backend cannot
    // confirm disconnection, warn the user but allow navigation.
    async function handleExit() {
        if (connecting || creatingSession || disconnecting) return;

        setDisconnecting(true);
        setPollingEnabled(false);
        setError('');

        try {
            await disconnectSensors();
        } catch (error) {
            console.warn('Sensor disconnection could not be confirmed:', error);
            const message = 'Could not confirm sensor disconnection. Check the recorder before starting another session.';
            if (Platform.OS === 'web') {
                window.alert(message);
            } else {
                Alert.alert('Sensor disconnection', message);
            }
        } finally {
            setDisconnecting(false);
        }

        // Clear local connection information, not the physical sensor state.
        setEmg(null);
        setImuConnected(false);
        setImuCount(0);
        setImuSensors([]);

        if (router.canDismiss()) {
            router.dismissAll();
        }

        router.replace(isWorkout ? '/workout' : '/');
    }

    // Connect or reconnect sensors
    async function handleConnect() {
        if (connecting || creatingSession || disconnecting) return;

        setConnecting(true);
        setError('');

        try {
            const status = await connectSensors();

            setEmg(status.emg);
            setImuConnected(status.imuConnected);
            setImuCount(status.imuCount);
            setImuExpected(status.imuExpected);
            setImuSensors(status.imuSensors);
            setPollingEnabled(true);

            if (!status.emg.connected || !status.imuConnected) {
                setError('Not all sensors could be connected.');
            }

        } catch (error) {
            setError(error instanceof Error ? error.message : 'Could not connect sensors. Please try again.');

        } finally {
            setConnecting(false);
        }
    }

    // Create and start a new session
    async function handleStartSession() {
        if (!allConnected || connecting || creatingSession || disconnecting) return;

        setCreatingSession(true);
        setError('');

        try {
            const user = await getUser();

            if (!user || !user.userId) {
                throw new Error('No user profile found.');
            }

            // Workout uses real session creation; baseline uses the baseline API flow.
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

    // Development-only shortcut to analysis using the baseline demo flow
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
    // Screen layout
    return (
        <SafeAreaView style={styles.container}>
            <View style={styles.content}>

                <Text style={styles.title}>Connect sensors</Text>

                <Text style={styles.subtitle}>
                    Make sure your sensors are correctly placed
                    and connected before starting your session.
                </Text>

                {/* EMG connection and battery status */}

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
                        {emgConnected
                            ? 'Connected'
                            : connecting
                                ? 'Connecting...'
                                : emg?.message ?? 'Not connected'}

                    </Text>

                    {emgConnected && emg?.battery != null && emg.battery >= 0 && (
                        <View style={styles.batteryRow}>
                            <Ionicons
                                name="battery-half-outline"
                                size={22}
                                color={emg.battery_status === 'low' ? '#B7791F' : '#2E7D32'}
                            />
                            <Text style={styles.batteryText}>
                                Battery: {Math.round(emg.battery)}%
                            </Text>
                        </View>
                    )}

                    {emgConnected && emg?.battery_status === 'low' && (
                        <Text style={styles.batteryWarning}>
                            Low battery – please charge the PLUX hub.
                        </Text>
                    )}

                </View>

                {/* IMU connection summary and individual sensor status */}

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
                                {sensor.position?.replace(/-/g, ' ') ?? 'Unassigned'}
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

                            {sensor.usable && sensor.battery_status === 'low' && (
                                <Ionicons
                                    name="battery-dead-outline"
                                    size={22}
                                    color="#B7791F"
                                />
                            )}
                        </View>
                    ))}

                    {imuSensors.some(
                        sensor => sensor.usable && sensor.battery_status === 'low'
                    ) && (
                            <Text style={styles.batteryWarning}>
                                Low battery – please charge the indicated IMU sensors.
                            </Text>
                        )}

                </View>

                {/* Connect or reconnect all required sensors */}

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
                            ? imuCount > 0 || emgConnected
                                ? 'Connecting missing sensors...'
                                : 'Connecting...'
                            : allConnected
                                ? 'Reconnect sensors'
                                : imuCount > 0 || emgConnected
                                    ? 'Connect missing sensors'
                                    : 'Connect sensors'}
                    </Text>
                </Pressable>

                {/* Error feedback and demo mode information */}

                {error !== '' && (
                    <Text style={styles.error}>{error}</Text>
                )}
                {(SIMULATE_SENSORS || (DEMO_MODE && !isWorkout)) && (
                    <Text style={styles.note}>
                        {SIMULATE_SENSORS
                            ? 'Demo mode – sensor connections are simulated.'
                            : 'Demo mode – baseline recordings are simulated.'}
                    </Text>
                )}

                {/* Start the selected session once all sensors are ready */}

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

                {/* Disconnect and leave the sensor setup screen */}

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

                {/* Development-only shortcut to baseline analysis */}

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

    // Layout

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

    // Page header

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

    // Sensor cards (emg and imu)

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

    // Connection status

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

    // Individual imu sensor details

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

    // Battery indicators and warnings

    batteryRow: {
        flexDirection: 'row',
        alignItems: 'center',
        gap: 8,
        marginTop: 12,
    },
    batteryText: {
        fontSize: 14,
        color: '#666666',
    },
    batteryWarning: {
        fontSize: 13,
        color: '#B7791F',
        marginTop: 8,
        lineHeight: 18,
    },

    // Connect / reconnect sensors button

    connectButton: {
        borderWidth: 1,
        borderColor: '#3659E3',
        borderRadius: 10,
        padding: 12,
        alignItems: 'center',
        marginTop: 12,
    },

    // Shared text style for connect and exit buttons
    connectText: {
        color: '#3659E3',
        fontSize: 15,
        fontWeight: '600',
    },

    // Start session button

    button: {
        backgroundColor: '#3659E3',
        borderRadius: 12,
        padding: 16,
        alignItems: 'center',
        marginTop: 16,
    },
    buttonText: {
        color: '#FFFFFF',
        fontSize: 16,
        fontWeight: 'bold',
    },

    // Disabled button state

    disabledButton: {
        backgroundColor: '#BBBBBB',
    },

    // Exit session button

    backButton: {
        alignItems: 'center',
        padding: 16,
    },

    // Error and information messages

    error: {
        color: '#C62828',
        fontSize: 14,
        textAlign: 'center',
        marginTop: 12,
    },
    note: {
        fontSize: 13,
        color: '#888888',
        textAlign: 'center',
    },

    // Debug button (development only)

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
});
