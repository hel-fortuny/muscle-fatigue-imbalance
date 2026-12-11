import PrimaryButton from '@/components/shared/PrimaryButton';
import ScreenContainer from '@/components/shared/ScreenContainer';
import SecondaryButton from '@/components/shared/SecondaryButton';
import { skipBaseline, UserProfile } from '@/services/userStorage';
import { useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { StyleSheet, Text } from 'react-native';


// ==================================================
// COMPONENT PROPERTIES
// ==================================================

// Receive the currently stored user profile from
// the shared home screen.
type Props = {
    user: UserProfile;
};


// ==================================================
// BEGINNER HOME SCREEN
// ==================================================

// Display the home screen based on the user's baseline status.
// Beginner users can complete a personal baseline or skip it
// and return to it later.
export default function BeginnerHome({ user }: Props) {
    const router = useRouter();

    // Store the baseline skip status locally so that the
    // interface updates immediately after the user skips it.
    const [baselineSkipped, setBaselineSkipped] = useState(
        user.baselineSkipped ?? false
    );

    // Track the saving process and prevent repeated submissions.
    const [saving, setSaving] = useState(false);

    // Store error messages related to profile updates.
    const [error, setError] = useState('');

    // Synchronize the local state when the stored profile changes.
    useEffect(() => {
        setBaselineSkipped(user.baselineSkipped ?? false);
    }, [user.userId, user.baselineSkipped, user.baselineCompleted]);


    // ==================================================
    // SKIP BASELINE
    // ==================================================

    // Save the user's decision to skip the personal baseline
    // and update the home screen without restarting the app.
    async function handleSkipBaseline() {

        // Prevent repeated submissions while saving.
        if (saving) {
            return;
        }

        setSaving(true);
        setError('');

        try {
            // Persist the decision in the local user profile.
            await skipBaseline();

            // Update the interface immediately after saving.
            setBaselineSkipped(true);

        } catch {
            // Display an error if the profile could not be updated.
            setError('Unable to save your choice. Please try again.');

        } finally {
            // Re-enable the button after the operation finishes.
            setSaving(false);
        }
    }


    // ==================================================
    // USER INTERFACE
    // ==================================================

    return (
        <ScreenContainer>

            {/* Application title and introduction */}
            <Text style={styles.title}>
                Muscle App – Beginner
            </Text>

            <Text style={styles.subtitle}>
                Track your muscle activity and improve your training.
            </Text>


            {/* ==========================================
                STATE 1: PERSONAL BASELINE COMPLETED
                ========================================== */}

            {user.baselineCompleted ? (
                <>
                    <Text style={styles.completedStatus}>
                        Baseline completed
                    </Text>

                    <PrimaryButton
                        title="Start workout"
                        onPress={() => router.push('/workout')}
                    />

                    {/* Allow the user to update their personal baseline. */}
                    <SecondaryButton
                        title="Repeat baseline"
                        onPress={() => router.push('/baseline-intro')}
                    />
                </>


                /* ==========================================
                   STATE 2: PERSONAL BASELINE SKIPPED
                   ========================================== */

            ) : baselineSkipped ? (
                <>
                    <Text style={styles.baselineStatus}>
                        You have chosen to continue without
                        a personal baseline.
                    </Text>

                    {/* TODO: Backend support is required before
                        workouts without a personal baseline can
                        be recorded and analysed. */}
                    <PrimaryButton
                        title="Start workout"
                        onPress={() => router.push('/workout')}
                    />

                    {/* Allow the user to complete a baseline later. */}
                    <Text style={styles.note}>
                        You can complete your personal baseline
                        at any time to receive more personalized
                        feedback.
                    </Text>

                    <SecondaryButton
                        title="Complete personal baseline"
                        onPress={() => router.push('/baseline-intro')}
                    />
                </>


                /* ==========================================
                   STATE 3: NO BASELINE DECISION
                   ========================================== */

            ) : (
                <>
                    <Text style={styles.baselineStatus}>
                        A personal baseline helps us understand
                        your muscle activity and provide feedback
                        tailored to your performance.
                    </Text>

                    {/* Recommended option for personalized feedback. */}
                    <PrimaryButton
                        title="Start personal baseline"
                        onPress={() => router.push('/baseline-intro')}
                    />

                    {/* Explain that the baseline is optional. */}
                    <Text style={styles.note}>
                        Not ready to complete your baseline?
                        You can skip it for now and return later.
                    </Text>

                    <SecondaryButton
                        title={saving ? 'Saving...' : 'Skip for now'}
                        onPress={handleSkipBaseline}
                        disabled={saving}
                    />
                </>
            )}

            {/* Display errors related to saving the baseline preference. */}
            {error ? (
                <Text style={styles.errorText}>
                    {error}
                </Text>
            ) : null}

        </ScreenContainer>
    );
}


// ==================================================
// SCREEN STYLING
// ==================================================

const styles = StyleSheet.create({

    // Application title
    title: {
        fontSize: 32,
        fontWeight: 'bold',
        color: '#222222',
        textAlign: 'center',
    },

    // Introductory description
    subtitle: {
        fontSize: 16,
        color: '#666666',
        textAlign: 'center',
        marginTop: 12,
        marginBottom: 32,
    },

    // Information about the current baseline status
    baselineStatus: {
        fontSize: 16,
        color: '#666666',
        textAlign: 'center',
        marginBottom: 20,
        lineHeight: 24,
        maxWidth: 350,
    },

    // Confirmation of a completed personal baseline
    completedStatus: {
        fontSize: 16,
        color: '#27864A',
        fontWeight: '600',
        textAlign: 'center',
        marginBottom: 20,
    },

    // Additional information about optional baseline
    note: {
        fontSize: 14,
        color: '#666666',
        textAlign: 'center',
        lineHeight: 21,
        marginTop: 24,
        maxWidth: 350,
    },

    // Error message styling
    errorText: {
        fontSize: 14,
        color: '#C62828',
        textAlign: 'center',
        marginTop: 20,
    },
});