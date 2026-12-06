/**
 * Set performance component
 *
 * Presents exercise performance metrics for individual
 * fixed sets and failure sets.
 *
 * The component displays:
 * - Number of repetitions.
 * - Average repetition duration.
 * - Time under tension.
 * - Percentage change in repetition duration.
 * - Comparison of average repetition duration across sets.
 *
 * Performance metrics are provided by the signal processing
 * pipeline. The frontend handles set selection, formatting
 * and visualization of the results.
 */

import ExpandableSection from '@/components/ExpandableSection';
import { styles } from './resultsStyles';
import { BaselineResults } from '@/types/baselineResults';
import { useState } from 'react';
import { Text, View } from 'react-native';
import SetSelector from './SetSelector';

// Component properties
type Props = {
    results: BaselineResults;
    expanded: boolean;
    onToggle: () => void;
};

export default function SetPerformance({
    results,
    expanded,
    onToggle,
}: Props) {

    // Track the selected exercise set type and set index
    const [selectedPerformanceType, setSelectedPerformanceType] =
        useState<'set' | 'failure'>('set');

    const [selectedPerformanceSet, setSelectedPerformanceSet] =
        useState(0);

    // Filter exercise sets by the selected type and sort by index
    const performanceSets = results.sets
        .filter(set => set.kind === selectedPerformanceType)
        .sort((a, b) => a.index - b.index);

    // Retrieve the currently selected exercise set
    const currentPerformanceSet =
        performanceSets[selectedPerformanceSet];

    // Scale repetition duration bars relative to the longest
    // average repetition duration among the selected set type.
    // A minimum value of 1 prevents division by zero.
    const maxRepDuration = Math.max(
        1,
        ...performanceSets.map(set => set.mean_rep_s)
    );

    return (
        <ExpandableSection
            title="Set performance"
            icon="stats-chart-outline"
            expanded={expanded}
            onToggle={onToggle}
        >
            {/* Reusable selector for fixed sets and failure sets */}
            <SetSelector
                sets={performanceSets}
                selectedType={selectedPerformanceType}
                selectedSet={selectedPerformanceSet}
                onTypeChange={setSelectedPerformanceType}
                onSetChange={setSelectedPerformanceSet}
            />

            {/* Display performance metrics for the selected set */}
            {currentPerformanceSet ? (
                <>
                    {/* Repetition count and average repetition duration */}
                    <View style={styles.performanceGrid}>

                        <View style={styles.statItem}>
                            <Text style={styles.statLabel}>
                                Repetitions
                            </Text>

                            <Text style={styles.statValue}>
                                {currentPerformanceSet.n_reps}
                            </Text>
                        </View>

                        <View style={styles.statItem}>
                            <Text style={styles.statLabel}>
                                Avg. rep duration
                            </Text>

                            <Text style={styles.statValue}>
                                {currentPerformanceSet.mean_rep_s?.toFixed(2) ?? '–'} s
                            </Text>
                        </View>

                    </View>

                    {/* Time under tension and repetition duration change */}
                    <View style={styles.performanceGrid}>

                        <View style={styles.statItem}>
                            <Text style={styles.statLabel}>
                                Time under tension
                            </Text>

                            <Text style={styles.statValue}>
                                {currentPerformanceSet.time_under_tension_s?.toFixed(1) ?? '–'} s
                            </Text>
                        </View>

                        <View style={styles.statItem}>
                            <Text style={styles.statLabel}>
                                Rep duration change
                            </Text>

                            <Text style={styles.statValue}>
                                {currentPerformanceSet.rep_duration_change_pct?.toFixed(1) ?? '–'}%
                            </Text>
                        </View>

                    </View>
                </>
            ) : (
                // Fallback when no results are available for the selected set
                <Text style={styles.smallDescription}>
                    No set data available.
                </Text>
            )}

            {/* Compare average repetition duration across sets
                of the selected exercise type */}
            {performanceSets.length > 0 && (
                <>
                    <View style={styles.sectionDivider} />

                    <Text style={styles.sectionLabel}>
                        Average repetition duration
                    </Text>

                    {performanceSets.map(set => (
                        <View key={set.name} style={styles.barRow}>
                            <View style={styles.barHeader}>
                                <Text style={styles.statLabel}>
                                    Set {set.index}
                                </Text>

                                <Text style={styles.sectionLabel}>
                                    {set.mean_rep_s.toFixed(2)} s
                                </Text>
                            </View>

                            {/* Bar length relative to the shared duration scale */}
                            <View style={styles.barTrack}>
                                <View
                                    style={[
                                        styles.barFill,
                                        {
                                            width: `${set.mean_rep_s /
                                                maxRepDuration * 100}%`,
                                        },
                                    ]}
                                />
                            </View>
                        </View>
                    ))}

                    <Text style={styles.smallDescription}>
                        Comparison of average repetition duration
                        across sets.
                    </Text>
                </>
            )}

        </ExpandableSection>
    );
}