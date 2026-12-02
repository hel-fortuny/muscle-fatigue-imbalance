import { connectSensors, createSession, DEMO_MODE } from '@/services/api';
import { getUser } from '@/services/userStorage';
import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';
import { useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

export default function ConnectSensorsScreen() {
    const router = useRouter();

    const [emgConnected, setEmgConnected] = useState(false);
    const [imuConnected, setImuConnected] = useState(false);
    const [connecting, setConnecting] = useState(false);
    const [error, setError] = useState('');
    const [creatingSession, setCreatingSession] = useState(false);

    const allConnected = emgConnected && imuConnected;

    function handleExit() {
        if (router.canDismiss()) {
            router.dismissAll();
        }

        router.replace('/');
    }

    async function handleConnect() {
        setConnecting(true);
        setError('');
        setEmgConnected(false);
        setImuConnected(false);

        try {
            const status = await connectSensors();

            setEmgConnected(status.emgConnected);
            setImuConnected(status.imuConnected);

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
        if (!allConnected || connecting || creatingSession) return;

        setCreatingSession(true);
        setError('');

        try {
            const user = await getUser();

            if (!user || !user.userId) {
                throw new Error('No user profile found.');
            }

            const response = await createSession(user.userId);

            router.push({
                pathname: '/baseline-session',
                params: {
                    sessionId: response.session_id,
                },
            });

        } catch {
            setError('Could not create session. Please try again.');
        } finally {
            setCreatingSession(false);
        }
    }

    async function handleDebugAnalysis() {
        if (!__DEV__ || !DEMO_MODE || connecting || creatingSession) {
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
                        {emgConnected ? 'Connected' : 'Not connected'}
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
                        {imuConnected ? 'Connected' : 'Not connected'}
                    </Text>

                </View>

                <Pressable
                    style={[
                        styles.connectButton,
                        connecting && styles.disabledButton
                    ]}
                    disabled={connecting}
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
                    Demo mode – sensor connections are simulated.
                </Text>

                <Pressable
                    style={[
                        styles.button,
                        (!allConnected || connecting) && styles.disabledButton
                    ]}
                    disabled={!allConnected || connecting || creatingSession}
                    onPress={handleStartSession}
                >
                    <Text style={styles.buttonText}>
                        {creatingSession
                            ? 'Creating session...'
                            : 'Start baseline session'}
                    </Text>
                </Pressable>

                <Pressable
                    style={styles.backButton}
                    onPress={handleExit}
                    disabled={creatingSession}
                >
                    <Text style={styles.connectText}>
                        Exit baseline
                    </Text>
                </Pressable>

                {__DEV__ && DEMO_MODE && (
                    <Pressable
                        style={styles.debugButton}
                        onPress={handleDebugAnalysis}
                        disabled={connecting || creatingSession}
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
});