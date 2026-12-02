import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

export default function BaselineIntroScreen() {
    const router = useRouter();

    return (
        <SafeAreaView style={styles.container}>
            <ScrollView contentContainerStyle={styles.content}>

                <View style={styles.iconContainer}>
                    <Ionicons name="pulse-outline" size={48} color="#3659E3" />
                </View>

                <Text style={styles.title}>Baseline session</Text>

                <Text style={styles.subtitle}>
                    Let's establish your personal training baseline.
                    This will help us provide personalized feedback
                    during future workouts.
                </Text>

                <View style={styles.card}>
                    <Text style={styles.cardTitle}>What to expect</Text>
                    <Text style={styles.description}>
                        The session takes approximately 20 minutes
                        and consists of six physical tests.
                    </Text>
                </View>

                <View style={styles.card}>
                    <Text style={styles.cardTitle}>Session overview</Text>

                    {[
                        'Resting muscle activity',
                        'Maximum contraction – right arm',
                        'Maximum contraction – left arm',
                        'Light set',
                        'Fixed set',
                        'Failure set',
                    ].map((step, index) => (
                        <View key={step} style={styles.stepRow}>
                            <View style={styles.stepNumber}>
                                <Text style={styles.stepNumberText}>
                                    {index + 1}
                                </Text>
                            </View>

                            <Text style={styles.stepText}>{step}</Text>
                        </View>
                    ))}
                </View>

                <View style={styles.card}>
                    <Text style={styles.cardTitle}>Before you begin</Text>
                    <Text style={styles.description}>
                        Make sure you have your EMG and IMU sensors
                        ready, as well as the weights needed for
                        the exercises.
                    </Text>
                </View>

                <Text style={styles.note}>
                    You will be guided through each test and asked
                    questions about your perceived effort during
                    the session.
                </Text>

                <Pressable
                    style={styles.button}
                    onPress={() => router.push('/connect-sensors')}
                >
                    <Text style={styles.buttonText}>Get started</Text>
                </Pressable>

            </ScrollView>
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
    iconContainer: {
        width: 90,
        height: 90,
        borderRadius: 45,
        backgroundColor: '#E8EDFF',
        justifyContent: 'center',
        alignItems: 'center',
        alignSelf: 'center',
        marginVertical: 24,
    },
    title: {
        fontSize: 32,
        fontWeight: 'bold',
        color: '#222222',
        textAlign: 'center',
    },
    subtitle: {
        fontSize: 16,
        color: '#666666',
        textAlign: 'center',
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
    cardTitle: {
        fontSize: 18,
        fontWeight: 'bold',
        color: '#222222',
        marginBottom: 8,
    },
    description: {
        fontSize: 15,
        color: '#666666',
        lineHeight: 22,
    },
    note: {
        fontSize: 14,
        color: '#666666',
        lineHeight: 20,
        marginVertical: 16,
    },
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
    stepRow: {
        flexDirection: 'row',
        alignItems: 'center',
        gap: 12,
        paddingVertical: 10,
    },
    
    stepNumber: {
        width: 30,
        height: 30,
        borderRadius: 15,
        backgroundColor: '#E8EDFF',
        justifyContent: 'center',
        alignItems: 'center',
    },
    stepNumberText: {
        color: '#3659E3',
        fontWeight: 'bold',
        fontSize: 14,
    },
    stepText: {
        flex: 1,
        fontSize: 15,
        color: '#222222',
    },

});