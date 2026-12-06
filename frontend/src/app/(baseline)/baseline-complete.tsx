/**
 * Baseline completion screen
 *
 * Summarizes the completed baseline recordings and displays
 * completion status for each test category.
 *
 * Checks whether all required recordings in the baseline protocol
 * have been completed before allowing the user to proceed to analysis.
 *
 * In development mode, incomplete sessions can also proceed
 * to analysis for debugging and demonstration purposes.
 */

import { baselineProtocol } from '@/constants/baselineProtocol';
import { Ionicons } from '@expo/vector-icons';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

export default function BaselineCompleteScreen() {
    const router = useRouter();

    // Retrieve the session ID and completed recordings
    // from the baseline session screen
    const { sessionId, completedSteps } = useLocalSearchParams<{
        sessionId: string;
        completedSteps: string;
    }>();

    // Convert the serialized list of completed step IDs into an array
    const completed: string[] = completedSteps
        ? JSON.parse(completedSteps)
        : [];

    // Calculate overall session completion
    const totalRecordings = baselineProtocol.length;

    // Verify that every required protocol step has been completed
    const allCompleted = baselineProtocol.every(
        step => completed.includes(step.id)
    );

    // Calculate the percentage of completed recordings
    const completionProgress =
        completed.length / totalRecordings * 100;

    // Group individual recordings into test categories
    // for the session overview.
    // These groups must remain consistent with baselineProtocol.
    const testGroups = [
        {
            title: 'Resting muscle activity',
            ids: ['rest']
        },
        {
            title: 'Maximum contractions',
            ids: baselineProtocol
                .filter(step => step.id.startsWith('mvc_'))
                .map(step => step.id)
        },
        {
            title: 'Light set',
            ids: ['light_set']
        },
        {
            title: 'Fixed sets',
            ids: baselineProtocol
                .filter(step => step.id.startsWith('fixed_set_'))
                .map(step => step.id)
        },
        {
            title: 'Failure sets',
            ids: baselineProtocol
                .filter(step => step.id.startsWith('failure_set_'))
                .map(step => step.id)
        }
    ];

    // Navigate to the analysis screen
    function handleAnalyse() {
        if (!sessionId) return;

        // Only allow incomplete sessions to proceed in development mode
        if (!allCompleted && !__DEV__) return;

        router.push({
            pathname: '/baseline-analysis',
            params: { sessionId }
        });
    }

    return (
        <SafeAreaView style={styles.container}>
            <View style={styles.content}>

                {/* Session header */}
                <Text style={styles.subtitle}>
                    Baseline session
                </Text>

                {/* Overall session completion status */}
                <View style={styles.center}>

                    {/* Success or warning icon depending on completion */}
                    <View style={[
                        styles.iconCircle,
                        !allCompleted && styles.incompleteCircle
                    ]}>
                        <Ionicons
                            name={allCompleted
                                ? 'checkmark-circle-outline'
                                : 'alert-circle-outline'}
                            size={64}
                            color={allCompleted ? '#16803D' : '#B7791F'}
                        />
                    </View>

                    <Text style={styles.title}>
                        {allCompleted
                            ? 'Baseline complete!'
                            : 'Baseline incomplete'}
                    </Text>

                    <Text style={styles.description}>
                        {allCompleted
                            ? "You have completed your baseline session. Let's analyse your performance."
                            : 'Some recordings are missing from your baseline session.'}
                    </Text>

                </View>

                {/* Detailed session completion overview */}
                <View style={styles.card}>
                    <Text style={styles.cardTitle}>
                        Session overview
                    </Text>

                    {/* Total number of completed recordings */}
                    <Text style={styles.description}>
                        {completed.length} of {totalRecordings} recordings completed
                    </Text>

                    {/* Overall recording completion progress bar */}
                    <View style={styles.progressBar}>
                        <View
                            style={[
                                styles.progressFill,
                                { width: `${completionProgress}%` }
                            ]}
                        />
                    </View>

                    {/* Display completion status for each test category */}
                    {testGroups.map(group => {

                        // Count completed recordings within the category
                        const completedCount = group.ids.filter(
                            id => completed.includes(id)
                        ).length;

                        const groupComplete =
                            completedCount === group.ids.length;

                        return (
                            <View key={group.title} style={styles.overviewRow}>

                                {/* Indicate complete, partial or missing recordings */}
                                <Ionicons
                                    name={
                                        groupComplete
                                            ? 'checkmark-circle'
                                            : completedCount > 0
                                                ? 'ellipse'
                                                : 'ellipse-outline'
                                    }
                                    size={22}
                                    color={
                                        groupComplete
                                            ? '#16803D'
                                            : completedCount > 0
                                                ? '#3659E3'
                                                : '#888888'
                                    }
                                />

                                <Text style={styles.overviewText}>
                                    {group.title}
                                </Text>

                                {/* Completed recordings within this category */}
                                <Text style={styles.groupCount}>
                                    {completedCount}/{group.ids.length}
                                </Text>

                            </View>
                        );
                    })}

                </View>

                {/* Proceed to analysis.
                    Incomplete sessions are only allowed in development mode. */}
                <Pressable
                    style={[
                        styles.button,
                        !allCompleted && !__DEV__ && styles.disabledButton
                    ]}
                    onPress={handleAnalyse}
                    disabled={!allCompleted && !__DEV__}
                >
                    <Text style={styles.buttonText}>
                        {!allCompleted && __DEV__
                            ? 'Analyse session (debug)'
                            : 'Analyse session'}
                    </Text>
                </Pressable>

            </View>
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
        flex: 1,
        padding: 24,
        width: '100%',
        maxWidth: 450,
        alignSelf: 'center',
    },

    // Session header
    subtitle: {
        fontSize: 16,
        color: '#666666',
    },

    // Overall completion status
    center: {
        flex: 1,
        justifyContent: 'center',
        alignItems: 'center',
    },
    iconCircle: {
        width: 110,
        height: 110,
        borderRadius: 55,
        backgroundColor: '#E1F2E6',
        justifyContent: 'center',
        alignItems: 'center',
        marginBottom: 24,
    },
    incompleteCircle: {
        backgroundColor: '#FFF0DB',
    },
    title: {
        fontSize: 30,
        fontWeight: 'bold',
        color: '#222222',
        textAlign: 'center',
        marginBottom: 16,
    },
    description: {
        fontSize: 16,
        color: '#666666',
        textAlign: 'center',
        lineHeight: 24,
    },

    // Session overview card
    card: {
        backgroundColor: '#FFFFFF',
        borderRadius: 16,
        padding: 20,
        marginBottom: 16,
    },
    cardTitle: {
        fontSize: 18,
        fontWeight: 'bold',
        marginBottom: 16,
    },

    // Overall completion progress bar
    progressBar: {
        height: 8,
        backgroundColor: '#DDDDDD',
        borderRadius: 4,
        overflow: 'hidden',
        marginTop: 12,
        marginBottom: 24,
    },
    progressFill: {
        height: '100%',
        backgroundColor: '#3659E3',
        borderRadius: 4,
    },

    // Individual test category rows
    overviewRow: {
        flexDirection: 'row',
        alignItems: 'center',
        gap: 12,
        marginBottom: 12,
    },
    overviewText: {
        fontSize: 16,
        color: '#222222',
    },
    groupCount: {
        fontSize: 14,
        color: '#666666',
        marginLeft: 'auto',
    },

    // Primary action – proceed to analysis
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
    disabledButton: {
        backgroundColor: '#CCCCCC',
    },
});