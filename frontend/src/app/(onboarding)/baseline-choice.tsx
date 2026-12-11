import {
    getUser,
    skipBaseline,
    skipBaselineDebug,
    UserProfile,
} from '@/services/userStorage';
import { Ionicons } from '@expo/vector-icons';
import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useState } from 'react';
import {
    ActivityIndicator,
    Pressable,
    ScrollView,
    StyleSheet,
    Text,
    View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';


// ==================================================
// BASELINE CHOICE SCREEN
// ==================================================

// Final onboarding screen for Beginner users.
// Allows the user to complete a personal baseline or
// skip it before entering the main application.
// This screen is located outside the tab navigation.
export default function BaselineChoiceScreen() {
    const router = useRouter();
    // Store the current user profile and loading status.
    const [user, setUser] = useState<UserProfile | null>(null);
    const [loading, setLoading] = useState(true);

    // Track the saving process and display potential errors.
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState('');

    // ==================================================
    // LOAD USER PROFILE
    // ==================================================

    // Retrieve the current user profile to determine
    // which baseline options should be available.
    useFocusEffect(
        useCallback(() => {
            let active = true;

            async function loadUser() {
                setLoading(true);

                try {
                    // Retrieve the locally stored profile.
                    const savedUser = await getUser();

                    if (!active) {
                        return;
                    }

                    // Redirect if registration has not been completed.
                    if (!savedUser || !savedUser.profileCompleted) {
                        router.replace('/welcome');
                        return;
                    }

                    setUser(savedUser);

                } catch (err) {
                    console.error('Unable to load user profile:', err);

                    if (active) {
                        setError('Unable to load your profile.');
                    }

                } finally {
                    if (active) {
                        setLoading(false);
                    }
                }
            }

            loadUser();

            // Prevent state updates after leaving the screen.
            return () => {
                active = false;
            };

        }, [router])
    );


    // ==================================================
    // START PERSONAL BASELINE
    // ==================================================

    // Navigate to the baseline introduction without
    // changing the user's baseline status.
    function handleStartBaseline() {
        router.push('/baseline-intro');
    }


    // ==================================================
    // SKIP PERSONAL BASELINE
    // ==================================================

    // Save the user's decision and allow access
    // to the main application.
    async function handleSkipBaseline() {

        // Prevent repeated submissions while saving.
        if (saving) {
            return;
        }

        setSaving(true);
        setError('');

        try {
            // Persist the user's baseline preference locally.
            await skipBaseline();

            // Enter the main application after saving.
            router.replace('/');

        } catch (err) {
            console.error('Baseline skip failed:', err);
            setError('Unable to save your choice. Please try again.');

        } finally {
            setSaving(false);
        }
    }


    // ==================================================
    // DEBUG BASELINE BYPASS
    // ==================================================

    // Allow Intermediate users to enter the application
    // without completing a baseline during development.
    async function handleDebugBypass() {

        // Prevent access outside development builds.
        if (!__DEV__ || saving) {
            return;
        }

        setSaving(true);
        setError('');

        try {
            // Save the temporary development bypass.
            await skipBaselineDebug();

            // Enter the main application.
            router.replace('/');

        } catch (err) {
            console.error('Debug baseline bypass failed:', err);
            setError('Unable to enable debug bypass.');

        } finally {
            setSaving(false);
        }
    }

    // ==================================================
    // LOADING AND USER STATUS
    // ==================================================

    // Wait until the stored user profile has been retrieved.
    if (loading) {
        return (
            <View style={styles.loadingContainer}>
                <ActivityIndicator size="large" color="#3659E3" />
            </View>
        );
    }

    // Prevent rendering baseline options without a valid profile.
    if (!user) {
        return (
            <View style={styles.loadingContainer}>
                <Text style={styles.error}>
                    {error || 'No user profile found.'}
                </Text>

                <Pressable onPress={() => router.replace('/welcome')}>
                    <Text style={styles.secondaryButtonText}>
                        Return to welcome
                    </Text>
                </Pressable>
            </View>
        );
    }

    // Determine the user's training experience.
    const isBeginner = user.experience === 'Beginner';


    // ==================================================
    // USER INTERFACE
    // ==================================================

    return (
        <SafeAreaView style={styles.container}>
            <ScrollView contentContainerStyle={styles.content}>

                {/* Baseline illustration */}
                <View style={styles.iconContainer}>
                    <Ionicons
                        name="pulse-outline"
                        size={48}
                        color="#3659E3"
                    />
                </View>

                {/* Introduction to personalized training */}
                <Text style={styles.title}>
                    Personalize your training
                </Text>

                {/* Adapt the introduction to the user's experience level. */}
                <Text style={styles.subtitle}>
                    {isBeginner
                        ? 'Complete a personal baseline to help us understand your muscle activity and provide feedback tailored to your performance.'
                        : 'Complete your personal baseline before starting your first workout to establish individual reference measurements.'
                    }
                </Text>

                {/* Explain the personal baseline option */}
                <View style={styles.card}>
                    <Text style={styles.cardTitle}>
                        Personal baseline
                    </Text>

                    <Text style={styles.description}>
                        Establish individual reference measurements
                        for your future workouts.
                    </Text>

                    <View style={styles.infoRow}>
                        <Ionicons
                            name="time-outline"
                            size={20}
                            color="#666666"
                        />
                        <Text style={styles.description}>
                            Approximately 20 minutes
                        </Text>
                    </View>

                    <View style={styles.infoRow}>
                        <Ionicons
                            name="fitness-outline"
                            size={20}
                            color="#666666"
                        />
                        <Text style={styles.description}>
                            Six physical tests
                        </Text>
                    </View>
                </View>

                {/* Start the personal baseline flow */}
                <Pressable
                    style={[
                        styles.button,
                        saving && styles.disabledButton,
                    ]}
                    onPress={handleStartBaseline}
                    disabled={saving}
                >
                    <Text style={styles.buttonText}>
                        Start personal baseline
                    </Text>
                </Pressable>

                {/* ==========================================
    BEGINNER BASELINE OPTION
    ========================================== */}

                {/* Only Beginner users can skip the personal baseline. */}
                {isBeginner && (
                    <>
                        <Text style={styles.note}>
                            Not ready to complete your baseline?
                            You can skip it for now and complete it
                            later from your home screen.
                        </Text>

                        <Pressable
                            style={styles.secondaryButton}
                            onPress={handleSkipBaseline}
                            disabled={saving}
                        >
                            <Text style={styles.secondaryButtonText}>
                                {saving ? 'Saving...' : 'Skip for now'}
                            </Text>
                        </Pressable>
                    </>
                )}


                {/* ==========================================
    INTERMEDIATE BASELINE REQUIREMENT
    ========================================== */}

                {/* Intermediate users must complete a personal baseline. */}
                {!isBeginner && (
                    <Text style={styles.note}>
                        A personal baseline is required for
                        Intermediate training.
                    </Text>
                )}


                {/* ==========================================
    DEVELOPMENT-ONLY BYPASS
    ========================================== */}

                {/* Allow Intermediate frontend testing in development only. */}
                {__DEV__ && !isBeginner && (
                    <View style={styles.debugContainer}>

                        <Text style={styles.debugLabel}>
                            DEVELOPMENT ONLY
                        </Text>

                        <Pressable
                            style={styles.debugButton}
                            onPress={handleDebugBypass}
                            disabled={saving}
                        >
                            <Ionicons
                                name="bug-outline"
                                size={20}
                                color="#666666"
                            />

                            <Text style={styles.debugButtonText}>
                                {saving ? 'Saving...' : 'Go to app (debug)'}
                            </Text>
                        </Pressable>

                        <Text style={styles.debugNote}>
                            Allows frontend testing without
                            completing a personal baseline.
                        </Text>

                    </View>
                )}

                {/* Display errors related to profile updates */}
                {error !== '' && (
                    <Text style={styles.error}>
                        {error}
                    </Text>
                )}

            </ScrollView>
        </SafeAreaView>
    );
}


// ==================================================
// SCREEN STYLING
// ==================================================

const styles = StyleSheet.create({

    // Main layout and responsive content width
    container: {
        flex: 1,
        backgroundColor: '#F5F5F5',
    },
    content: {
        flexGrow: 1,
        justifyContent: 'center',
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
        marginBottom: 24,
    },

    // Screen title and introduction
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

    // Personal baseline information card
    card: {
        backgroundColor: '#FFFFFF',
        borderRadius: 16,
        padding: 20,
        marginBottom: 24,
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
    infoRow: {
        flexDirection: 'row',
        alignItems: 'center',
        gap: 10,
        marginTop: 14,
    },

    // Primary action button
    button: {
        backgroundColor: '#3659E3',
        borderRadius: 12,
        padding: 16,
        alignItems: 'center',
    },
    buttonText: {
        color: '#FFFFFF',
        fontSize: 16,
        fontWeight: 'bold',
    },
    disabledButton: {
        opacity: 0.5,
    },

    // Additional information about the optional baseline
    note: {
        fontSize: 14,
        color: '#666666',
        lineHeight: 21,
        textAlign: 'center',
        marginTop: 24,
    },

    // Secondary action button
    secondaryButton: {
        alignItems: 'center',
        padding: 16,
    },
    secondaryButtonText: {
        fontSize: 16,
        fontWeight: '600',
        color: '#3659E3',
    },

    // Error message
    error: {
        color: '#C62828',
        fontSize: 14,
        textAlign: 'center',
        marginTop: 12,
    },
    // Loading state
    loadingContainer: {
        flex: 1,
        backgroundColor: '#F5F5F5',
        justifyContent: 'center',
        alignItems: 'center',
        padding: 24,
    },

    // Development-only bypass section
    debugContainer: {
        borderWidth: 1,
        borderColor: '#AAAAAA',
        borderStyle: 'dashed',
        borderRadius: 12,
        padding: 16,
        marginTop: 32,
    },
    debugLabel: {
        fontSize: 11,
        fontWeight: 'bold',
        color: '#888888',
        textAlign: 'center',
        letterSpacing: 1,
        marginBottom: 12,
    },
    debugButton: {
        flexDirection: 'row',
        justifyContent: 'center',
        alignItems: 'center',
        gap: 8,
        padding: 12,
    },
    debugButtonText: {
        fontSize: 15,
        fontWeight: '600',
        color: '#666666',
    },
    debugNote: {
        fontSize: 12,
        color: '#888888',
        textAlign: 'center',
        lineHeight: 18,
        marginTop: 8,
    },
});