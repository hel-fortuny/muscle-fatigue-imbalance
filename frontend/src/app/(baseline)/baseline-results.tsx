/**
 * Baseline results screen
 *
 * Retrieves and presents the baseline analysis results,
 * including session statistics, key takeaways and detailed
 * analysis of muscle fatigue, muscle imbalance and set performance.
 *
 * Detailed analysis sections are implemented as separate
 * components to improve readability and maintainability.
 *
 * Only one analysis section can be expanded at a time.
 *
 * When the user finishes the baseline, the completion status
 * is saved to the local user profile before returning to Home.
 */

// Analysis components and shared styling
import ExpandableSection from '@/components/ExpandableSection';
import FatigueAnalysis from '@/components/baseline/FatigueAnalysis';
import MuscleImbalance from '@/components/baseline/MuscleImbalance';
import SetPerformance from '@/components/baseline/SetPerformance';
import { styles } from '@/components/baseline/resultsStyles';

// Storage services and result types
import { getBaselineResults } from '@/services/resultsStorage';
import { markBaselineCompleted } from '@/services/userStorage';
import { BaselineResults } from '@/types/baselineResults';

import { Ionicons } from '@expo/vector-icons';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import {
    Pressable,
    ScrollView,
    Text,
    View
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

// Identifiers for the expandable analysis sections
type SectionId =
    | 'fatigue'
    | 'imbalance'
    | 'performance'
    | 'technical';

export default function BaselineResultsScreen() {
    const router = useRouter();

    // Retrieve the session ID from the analysis screen
    const { sessionId } = useLocalSearchParams<{
        sessionId: string;
    }>();

    // Retrieve the temporarily stored analysis results
    const results = getBaselineResults() as BaselineResults | null;

    // Track which analysis section is currently expanded
    const [expandedSection, setExpandedSection] =
        useState<SectionId | null>(null);

    // Baseline completion and error feedback
    const [finishing, setFinishing] = useState(false);
    const [error, setError] = useState('');

    // Expand the selected section and collapse any previously
    // expanded section. Selecting the same section closes it.
    function toggleSection(section: SectionId) {
        setExpandedSection(previous =>
            previous === section ? null : section
        );
    }

    // Clear the session navigation stack and return to Home
    function returnToHome() {
        if (router.canDismiss()) {
            router.dismissAll();
        }

        router.replace('/');
    }

    // Save the baseline completion status to the local user profile
    async function finishBaseline() {
        if (finishing) return;

        if (!sessionId) {
            setError('Session ID is missing.');
            return;
        }

        setFinishing(true);
        setError('');

        try {
            await markBaselineCompleted(sessionId);
            returnToHome();
        } catch {
            setError('Could not save baseline status. Please try again.');
        } finally {
            setFinishing(false);
        }
    }

    // Fallback screen if no analysis results are available
    if (!results) {
        return (
            <SafeAreaView style={styles.container}>
                <View style={styles.content}>
                    <Text style={styles.title}>
                        No results available
                    </Text>

                    <Pressable
                        style={styles.button}
                        onPress={returnToHome}
                    >
                        <Text style={styles.buttonText}>
                            Return to Home
                        </Text>
                    </Pressable>
                </View>
            </SafeAreaView>
        );
    }

    return (
        <SafeAreaView style={styles.container}>
            <ScrollView contentContainerStyle={styles.content}>

                {/* Results header */}
                <View style={styles.header}>
                    <Ionicons
                        name="checkmark-circle-outline"
                        size={48}
                        color="#16803D"
                    />

                    <Text style={styles.title}>
                        Baseline results
                    </Text>

                    <Text style={styles.description}>
                        Understand your muscle activity,
                        fatigue and balance.
                    </Text>
                </View>

                {/* Summary of recordings and exercise sets */}
                <View style={styles.card}>
                    <Text style={styles.cardTitle}>
                        Session overview
                    </Text>

                    <View style={styles.statsRow}>
                        <View style={styles.statItem}>
                            <Text style={styles.statValue}>
                                {results.recordings.length}
                            </Text>

                            <Text style={styles.statLabel}>
                                Recordings
                            </Text>
                        </View>

                        <View style={styles.statItem}>
                            <Text style={styles.statValue}>
                                {results.sets.length}
                            </Text>

                            <Text style={styles.statLabel}>
                                Exercise sets
                            </Text>
                        </View>
                    </View>
                </View>

                {/* Key findings provided in the analysis results */}
                <View style={styles.card}>
                    <Text style={styles.cardTitle}>
                        Key takeaways
                    </Text>

                    {results.takeaways.map((takeaway, index) => (
                        <View key={index} style={styles.takeawayRow}>
                            <Ionicons
                                name="information-circle-outline"
                                size={22}
                                color="#3659E3"
                            />

                            <Text style={styles.takeawayText}>
                                {takeaway}
                            </Text>
                        </View>
                    ))}
                </View>

                {/* Detailed analysis sections */}
                <Text style={styles.cardTitle}>
                    Detailed analysis
                </Text>

                {/* Muscle fatigue indicators and fatigue development */}
                <FatigueAnalysis
                    results={results}
                    expanded={expandedSection === 'fatigue'}
                    onToggle={() => toggleSection('fatigue')}
                />

                {/* Comparison of muscle activity between both arms */}
                <MuscleImbalance
                    results={results}
                    expanded={expandedSection === 'imbalance'}
                    onToggle={() => toggleSection('imbalance')}
                />

                {/* Exercise set and repetition performance */}
                <SetPerformance
                    results={results}
                    expanded={expandedSection === 'performance'}
                    onToggle={() => toggleSection('performance')}
                />

                {/* Development-only placeholder for future technical details */}
                {__DEV__ && (
                    <ExpandableSection
                        title="Technical details"
                        icon="pulse-outline"
                        expanded={expandedSection === 'technical'}
                        onToggle={() => toggleSection('technical')}
                    >
                        <Text>Calibration and signal quality</Text>
                    </ExpandableSection>
                )}

                {/* Display errors related to saving baseline completion */}
                {error !== '' && (
                    <Text style={{ color: '#B91C1C' }}>
                        {error}
                    </Text>
                )}

                {/* Save baseline completion and return to Home */}
                <Pressable
                    style={[
                        styles.button,
                        finishing && { opacity: 0.6 },
                    ]}
                    onPress={finishBaseline}
                    disabled={finishing}
                >
                    <Text style={styles.buttonText}>
                        {finishing ? 'Saving...' : 'Finish baseline'}
                    </Text>
                </Pressable>

            </ScrollView>
        </SafeAreaView>
    );
}