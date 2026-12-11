import Card from '@/components/shared/Card';
import SecondaryButton from '@/components/shared/SecondaryButton';
import type { UserProfile } from '@/services/userStorage';
import { Ionicons } from '@expo/vector-icons';
import { StyleSheet, Text, View } from 'react-native';


// ==================================================
// COMPONENT PROPERTIES
// ==================================================

type Props = {
    user: UserProfile;
    onStartBaseline: () => void;
};


// ==================================================
// SHARED BASELINE STATUS
// ==================================================

// Display the user's current baseline status and provide
// access to the personal baseline assessment.
export default function BaselineStatus({
    user,
    onStartBaseline,
}: Props) {

    // Determine the current baseline status and experience level.
    const isCompleted = user.baselineCompleted === true;
    const isBeginner = user.experience === 'Beginner';

    // Select the appropriate description based on the user profile.
    const description = isCompleted
        ? 'Your personal baseline is available.'
        : isBeginner
            ? 'Complete your baseline for more personalized feedback.'
            : 'A personal baseline is required before recording workouts.';

    // Select the action based on whether a baseline already exists.
    const buttonTitle = isCompleted
        ? 'Repeat baseline'
        : 'Complete baseline';


    // ==================================================
    // USER INTERFACE
    // ==================================================

    return (
        <Card>

            <Text style={styles.title}>
                Personal baseline
            </Text>

            {/* Display the current baseline status. */}
            <View style={styles.statusRow}>
                <Ionicons
                    name={
                        isCompleted
                            ? 'checkmark-circle-outline'
                            : 'information-circle-outline'
                    }
                    size={22}
                    color={isCompleted ? '#27864A' : '#666666'}
                />

                <Text style={[
                    styles.statusText,
                    isCompleted && styles.completedStatus,
                ]}>
                    {isCompleted ? 'Completed' : 'Not completed'}
                </Text>
            </View>

            {/* Explain the baseline status to the user. */}
            <Text style={styles.description}>
                {description}
            </Text>

            {/* Allow users to complete or repeat their baseline. */}
            <SecondaryButton
                title={buttonTitle}
                onPress={onStartBaseline}
            />

        </Card>
    );
}


// ==================================================
// COMPONENT STYLING
// ==================================================

const styles = StyleSheet.create({

    // Card heading
    title: {
        fontSize: 18,
        fontWeight: '600',
        color: '#222222',
    },

    // Horizontal layout for the status icon and text
    statusRow: {
        flexDirection: 'row',
        alignItems: 'center',
        gap: 8,
    },

    // Default baseline status
    statusText: {
        fontSize: 14,
        fontWeight: '500',
        color: '#666666',
    },

    // Completed baseline status
    completedStatus: {
        color: '#27864A',
    },

    // Explanatory text
    description: {
        fontSize: 14,
        color: '#666666',
        lineHeight: 21,
    },
});