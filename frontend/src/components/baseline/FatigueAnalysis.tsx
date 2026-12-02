import ExpandableSection from '@/components/ExpandableSection';
import { styles } from './resultsStyles';
import { BaselineResults } from '@/types/baselineResults';
import { useState } from 'react';
import { Pressable, Text, View } from 'react-native';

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
    const [selectedFailureSet, setSelectedFailureSet] = useState(0);

    const failureSets = results.sets
        .filter(set => set.kind === 'failure')
        .sort((a, b) => a.index - b.index);

    const selectedSet = failureSets[selectedFailureSet];

    const totalFailureReps = failureSets.reduce(
        (total, set) => total + set.n_reps,
        0
    );

    const firstFailureReps = failureSets[0]?.n_reps ?? 0;

    const lastFailureReps =
        failureSets[failureSets.length - 1]?.n_reps ?? 0;

    const repetitionDecrease =
        failureSets.length >= 2 && firstFailureReps > 0
            ? ((firstFailureReps - lastFailureReps)
                / firstFailureReps) * 100
            : null;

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

                    <View style={styles.barTrack}>
                        <View
                            style={[
                                styles.barFill,
                                {
                                    width: `${set.n_reps / maxFailureReps * 100
                                        }%`,
                                },
                            ]}
                        />
                    </View>
                </View>
            ))}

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

            <Text style={styles.sectionLabel}>
                Fatigue onset by failure set
            </Text>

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

            {selectedSet && (
                <>
                    <Text style={styles.smallDescription}>
                        Failure set {selectedSet.index} ·{' '}
                        {selectedSet.n_reps} repetitions
                    </Text>

                    {(['left', 'right'] as const).map(side => {
                        const onset =
                            selectedSet.fatigue[side].onset_rep;

                        return (
                            <View key={side} style={styles.statItem}>
                                <Text style={styles.statLabel}>
                                    {side === 'left'
                                        ? 'Left arm'
                                        : 'Right arm'}
                                </Text>

                                <Text style={styles.sectionLabel}>
                                    {onset != null
                                        ? `Rep ${onset} of ${selectedSet.n_reps}`
                                        : 'Not detected'}
                                </Text>

                                {onset != null && selectedSet.n_reps > 0 && (
                                    <View style={styles.barTrack}>
                                        <View
                                            style={[
                                                styles.barFill,
                                                {
                                                    width: `${onset /
                                                        selectedSet.n_reps *
                                                        100
                                                        }%`,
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

                    <Text style={styles.smallDescription}>
                        Not detected does not necessarily mean
                        that the muscle was not fatigued.
                    </Text>

                </>
            )}
        </ExpandableSection>
    );
}