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

import ExpandableSection from '@/components/ExpandableSection';
import FatigueAnalysis from '@/components/baseline/FatigueAnalysis';
import MuscleImbalance from '@/components/baseline/MuscleImbalance';
import SetPerformance from '@/components/baseline/SetPerformance';
import { styles } from '@/components/baseline/resultsStyles';
import { BaselineResults } from '@/types/baselineResults';

import { Ionicons } from '@expo/vector-icons';
import { useState } from 'react';
import {
    Pressable,
    ScrollView,
    Text,
    View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

// Identifiers for the expandable analysis sections
type SectionId =
    | 'fatigue'
    | 'imbalance'
    | 'performance'
    | 'technical';

type Props = {
    results: BaselineResults;
    finishing: boolean;
    error: string;
    onFinish: () => void;
};

export default function IntermediateBaselineResults({
    results,
    finishing,
    error,
    onFinish,
}: Props) {

    // Track which analysis section is currently expanded.
    const [expandedSection, setExpandedSection] =
        useState<SectionId | null>(null);

    // Expand the selected section and collapse the previous one.
    function toggleSection(section: SectionId) {
        setExpandedSection(previous =>
            previous === section ? null : section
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
                    onPress={onFinish}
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