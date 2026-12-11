/**
 * Baseline introduction screen
 *
 * Introduces the purpose and structure of the baseline session.
 * Provides an overview of the physical tests, required equipment
 * and subjective effort assessments.
 *
 * The baseline is intended to establish individual reference
 * measurements for personalized feedback during future workouts.
 *
 * The session overview and estimated duration are currently
 * hardcoded and must be kept consistent with the baseline protocol.
 */

import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

export default function BaselineIntroScreen() {
    const router = useRouter();

    // ==================================================
    // EXIT BASELINE INTRODUCTION
    // ==================================================

    // Return to the previous screen without changing the
    // user's baseline completion or skip status.
    //
    // During onboarding, this returns to the baseline choice.
    // After onboarding, this returns to the main application.
    function handleExit() {

        // Return to the screen that opened the baseline introduction.
        if (router.canGoBack()) {
            router.back();
            return;
        }

        // Fall back to the main route if no navigation history exists.
        // The tab layout will check the user's onboarding status
        // and redirect to baseline-choice if necessary.
        router.replace('/');
    }

    return (
        <SafeAreaView style={styles.container}>

            {/* Fixed header aligned with the main content width. Keeps the close button accessible while scrolling. */}
            <View style={styles.header}>
                <Pressable
                    style={styles.exitButton}
                    onPress={handleExit}
                    accessibilityLabel="Exit baseline"
                    accessibilityRole="button"
                >
                    <Ionicons
                        name="close-outline"
                        size={28}
                        color="#666666"
                    />
                </Pressable>
            </View>

            <ScrollView contentContainerStyle={styles.content}>


                {/* Baseline illustration */}
                <View style={styles.iconContainer}>
                    <Ionicons name="pulse-outline" size={48} color="#3659E3" />
                </View>

                {/* Session title and purpose */}
                <Text style={styles.title}>Baseline session</Text>

                <Text style={styles.subtitle}>
                    Let's establish your personal training baseline.
                    This will help us provide personalized feedback
                    during future workouts.
                </Text>

                {/* Estimated session duration and structure */}
                <View style={styles.card}>
                    <Text style={styles.cardTitle}>What to expect</Text>
                    <Text style={styles.description}>
                        The session takes approximately 20 minutes
                        and consists of six physical tests.
                    </Text>
                </View>

                {/* Overview of the baseline test categories */}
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

                {/* Required sensors and exercise equipment */}
                <View style={styles.card}>
                    <Text style={styles.cardTitle}>Before you begin</Text>
                    <Text style={styles.description}>
                        Make sure you have your EMG and IMU sensors
                        ready, as well as the weights needed for
                        the exercises.
                    </Text>
                </View>

                {/* Introduce the guided tests and subjective effort questions */}
                <Text style={styles.note}>
                    You will be guided through each test and asked
                    questions about your perceived effort during
                    the session.
                </Text>

                {/* Navigate to the shared sensor connection screen.
                    Baseline is the default session mode. */}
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

// Screen styling
const styles = StyleSheet.create({

    // Main layout and responsive content width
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

    // Baseline illustration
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

    // Screen title and introductory text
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

    // Information cards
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

    // Numbered session overview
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

    // Additional session information
    note: {
        fontSize: 14,
        color: '#666666',
        lineHeight: 20,
        marginVertical: 16,
    },

    // Primary action – proceed to sensor connection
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

    // Match the width of the main content on both
    // mobile devices and desktop browsers.
    header: {
        width: '100%',
        maxWidth: 450,
        alignSelf: 'center',
        alignItems: 'flex-end',
        paddingHorizontal: 16,
    },

    // Provide a sufficiently large touch area
    // for the close button.
    exitButton: {
        width: 44,
        height: 44,
        justifyContent: 'center',
        alignItems: 'center',
    },
});