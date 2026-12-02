import ExpandableSection from '@/components/ExpandableSection';
import { styles } from './resultsStyles';
import { BaselineResults } from '@/types/baselineResults';
import { useState } from 'react';
import { Text, View } from 'react-native';
import SetSelector from './SetSelector';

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
    const [selectedPerformanceType, setSelectedPerformanceType] =
        useState<'set' | 'failure'>('set');

    const [selectedPerformanceSet, setSelectedPerformanceSet] =
        useState(0);

    const performanceSets = results.sets
        .filter(set => set.kind === selectedPerformanceType)
        .sort((a, b) => a.index - b.index);

    const currentPerformanceSet =
        performanceSets[selectedPerformanceSet];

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
            {/* Select individual set */}

            <SetSelector
                sets={performanceSets}
                selectedType={selectedPerformanceType}
                selectedSet={selectedPerformanceSet}
                onTypeChange={setSelectedPerformanceType}
                onSetChange={setSelectedPerformanceSet}
            />

            {/* Selected set metrics */}

            {currentPerformanceSet ? (
                <>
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
                <Text style={styles.smallDescription}>
                    No set data available.
                </Text>
            )}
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