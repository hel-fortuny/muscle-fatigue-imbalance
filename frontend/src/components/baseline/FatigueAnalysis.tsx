/**
 * Fatigue analysis component
 *
 * Presents fatigue-related results from the baseline failure sets.
 *
 * The component displays:
 * - Number of repetitions in each failure set.
 * - Total number of repetitions across all failure sets.
 * - Percentage decrease in repetitions between the first and last set.
 * - Detected fatigue onset for the left and right arm.
 *
 * Repetition statistics are calculated in the frontend using
 * the repetition counts provided in the analysis results.
 *
 * Fatigue onset is determined by the signal processing pipeline
 * and is only visualized by this component.
 */

import ExpandableSection from '@/components/ExpandableSection';
import { styles } from './resultsStyles';
import { BaselineResults } from '@/types/baselineResults';
import { useState } from 'react';
import { Pressable, Text, View } from 'react-native';

// Component properties
type Props = {
    results: BaselineResults;
    expanded: boolean;
    onToggle: () => void;
};

export default function FatigueAnalysis({
    results,
    expanded,
    onToggle,
}: Props) {

    // Track the selected failure set for fatigue onset visualization
    const [selectedFailureSet, setSelectedFailureSet] = useState(0);

    // Extract failure sets and sort them by their set index
    const failureSets = results.sets
        .filter(set => set.kind === 'failure')
        .sort((a, b) => a.index - b.index);

    // Retrieve the currently selected failure set
    const selectedSet = failureSets[selectedFailureSet];

    // Calculate the total number of repetitions across failure sets
    const totalFailureReps = failureSets.reduce(
        (total, set) => total + set.n_reps,
        0
    );

    // Retrieve repetition counts from the first and last failure set
    const firstFailureReps = failureSets[0]?.n_reps ?? 0;

    const lastFailureReps =
        failureSets[failureSets.length - 1]?.n_reps ?? 0;

    // Calculate the percentage decrease in repetitions.
    // Requires at least two sets and a non-zero initial repetition count.
    const repetitionDecrease =
        failureSets.length >= 2 && firstFailureReps > 0
            ? ((firstFailureReps - lastFailureReps)
                / firstFailureReps) * 100
            : null;

    // Normalize repetition bars relative to the highest repetition count.
    // A minimum value of 1 prevents division by zero.
    const maxFailureReps = Math.max(
        1,
        ...failureSets.map(set => set.n_reps)
    );

    return (
        <ExpandableSection
            title="Fatigue analysis"
            icon="trending-down-outline"
            expanded={expanded}
            onToggle={onToggle}
        >
            <Text style={styles.description}>
                Based on your sets to failure.
            </Text>

            {/* Repetition comparison across failure sets */}
            <Text style={styles.sectionLabel}>
                Repetitions across failure sets
            </Text>

            {failureSets.map(set => (
                <View key={set.name} style={styles.barRow}>
                    <View style={styles.barHeader}>
                        <Text style={styles.statLabel}>
                            Failure set {set.index}
                        </Text>

                        <Text style={styles.sectionLabel}>
                            {set.n_reps} reps
                        </Text>
                    </View>

                    {/* Bar length relative to the maximum repetition count */}
                    <View style={styles.barTrack}>
                        <View
                            style={[
                                styles.barFill,
                                {
                                    width: `${set.n_reps / maxFailureReps * 100}%`,
                                },
                            ]}
                        />
                    </View>
                </View>
            ))}

            {/* Summary statistics across failure sets */}
            <View style={styles.statsRow}>
                <View style={styles.statItem}>
                    <Text style={styles.statLabel}>
                        Total repetitions
                    </Text>

                    <Text style={styles.statValue}>
                        {totalFailureReps}
                    </Text>
                </View>

                <View style={styles.statItem}>
                    <Text style={styles.statLabel}>
                        Repetition decrease
                    </Text>

                    <Text style={styles.statValue}>
                        {repetitionDecrease !== null
                            ? `${repetitionDecrease.toFixed(1)}%`
                            : '–'}
                    </Text>
                </View>
            </View>

            <Text style={styles.smallDescription}>
                Comparison between your first and last failure set.
            </Text>

            <View style={styles.sectionDivider} />

            {/* Fatigue onset analysis for individual failure sets */}
            <Text style={styles.sectionLabel}>
                Fatigue onset by failure set
            </Text>

            {/* Allow the user to select a failure set */}
            <View style={styles.setSelector}>
                {failureSets.map((set, index) => (
                    <Pressable
                        key={set.name}
                        style={[
                            styles.setOption,
                            selectedFailureSet === index &&
                            styles.selectedSetOption,
                        ]}
                        onPress={() => setSelectedFailureSet(index)}
                    >
                        <Text
                            style={[
                                styles.setOptionText,
                                selectedFailureSet === index &&
                                styles.selectedSetOptionText,
                            ]}
                        >
                            Failure {set.index}
                        </Text>
                    </Pressable>
                ))}
            </View>

            {/* Display fatigue onset for the selected failure set */}
            {selectedSet && (
                <>
                    <Text style={styles.smallDescription}>
                        Failure set {selectedSet.index} ·{' '}
                        {selectedSet.n_reps} repetitions
                    </Text>

                    {/* Display fatigue onset separately for each arm */}
                    {(['left', 'right'] as const).map(side => {

                        // Fatigue onset provided by the analysis results
                        const onset =
                            selectedSet.fatigue[side].onset_rep;

                        return (
                            <View key={side} style={styles.statItem}>
                                <Text style={styles.statLabel}>
                                    {side === 'left'
                                        ? 'Left arm'
                                        : 'Right arm'}
                                </Text>

                                {/* Display the repetition at which fatigue onset was detected */}
                                <Text style={styles.sectionLabel}>
                                    {onset != null
                                        ? `Rep ${onset} of ${selectedSet.n_reps}`
                                        : 'Not detected'}
                                </Text>

                                {/* Visualize onset relative to the total repetitions in the set */}
                                {onset != null && selectedSet.n_reps > 0 && (
                                    <View style={styles.barTrack}>
                                        <View
                                            style={[
                                                styles.barFill,
                                                {
                                                    width: `${onset / selectedSet.n_reps * 100}%`,

                                                    // Distinguish the left and right arm by color
                                                    backgroundColor:
                                                        side === 'left'
                                                            ? '#3659E3'
                                                            : '#E69B45',
                                                },
                                            ]}
                                        />
                                    </View>
                                )}
                            </View>
                        );
                    })}

                    {/* Clarify the interpretation of undetected fatigue onset */}
                    <Text style={styles.smallDescription}>
                        Not detected does not necessarily mean
                        that the muscle was not fatigued.
                    </Text>
                </>
            )}
        </ExpandableSection>
    );
}