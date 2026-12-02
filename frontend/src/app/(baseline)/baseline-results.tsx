import ExpandableSection from '@/components/ExpandableSection';
import { getBaselineResults } from '@/services/resultsStorage';
import { BaselineResults } from '@/types/baselineResults';
import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';
import { useState } from 'react';
import {
    Pressable,
    ScrollView,
    StyleSheet,
    Text,
    View
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

export default function BaselineResultsScreen() {
    const router = useRouter();
    const [selectedFailureSet, setSelectedFailureSet] = useState(0);
    const [imbalanceSetType, setImbalanceSetType] =
        useState<'set' | 'failure'>('set');
    const [selectedImbalanceSet, setSelectedImbalanceSet] =
        useState(0);
    const results = getBaselineResults() as BaselineResults | null;

    if (!results) {
        return (
            <SafeAreaView style={styles.container}>
                <View style={styles.content}>
                    <Text style={styles.title}>
                        No results available
                    </Text>

                    <Pressable
                        style={styles.button}
                        onPress={() => router.replace('/')}
                    >
                        <Text style={styles.buttonText}>
                            Return to Home
                        </Text>
                    </Pressable>
                </View>
            </SafeAreaView>
        );
    }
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

    const overallAsymmetry = results.summary.asymmetry;

    const imbalanceSets = results.sets
        .filter(set => set.kind === imbalanceSetType)
        .sort((a, b) => a.index - b.index);

    const selectedImbalance =
        imbalanceSets[selectedImbalanceSet];

    const activationScale = Math.max(
        100,
        selectedImbalance?.effort_pct_mvc?.left ?? 0,
        selectedImbalance?.effort_pct_mvc?.right ?? 0
    );

    return (
        <SafeAreaView style={styles.container}>
            <ScrollView contentContainerStyle={styles.content}>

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

                <Text style={styles.cardTitle}>
                    Detailed analysis
                </Text>

                <ExpandableSection
                    title="Fatigue analysis"
                    icon="trending-down-outline"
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

                <ExpandableSection
                    title="Muscle imbalance"
                    icon="scale-outline"
                >
                    <Text style={styles.description}>
                        Compare muscle activation between your left and right arm.
                    </Text>

                    {/* Overall imbalance */}

                    <View style={styles.overallCard}>
                        <Text style={styles.statLabel}>
                            Overall activation asymmetry
                        </Text>

                        <Text style={styles.statValue}>
                            {overallAsymmetry.mean_si_pct != null
                                ? `${Math.abs(overallAsymmetry.mean_si_pct).toFixed(1)}%`
                                : '–'}
                        </Text>

                        <Text style={styles.sectionLabel}>
                            {overallAsymmetry.level === 'notable'
                                ? 'Notable imbalance'
                                : overallAsymmetry.level}
                        </Text>

                        <Text style={styles.smallDescription}>
                            {overallAsymmetry.harder_working_side === 'left'
                                ? 'Higher relative activation in left arm.'
                                : overallAsymmetry.harder_working_side === 'right'
                                    ? 'Higher relative activation in right arm.'
                                    : 'No dominant side identified.'}
                        </Text>
                    </View>

                    <View style={styles.sectionDivider} />

                    {/* Select type of set */}

                    <Text style={styles.sectionLabel}>
                        Muscle imbalance by set
                    </Text>

                    <View style={styles.setSelector}>
                        {(['set', 'failure'] as const).map(type => (
                            <Pressable
                                key={type}
                                style={[
                                    styles.setOption,
                                    imbalanceSetType === type &&
                                    styles.selectedSetOption,
                                ]}
                                onPress={() => {
                                    setImbalanceSetType(type);
                                    setSelectedImbalanceSet(0);
                                }}
                            >
                                <Text
                                    style={[
                                        styles.setOptionText,
                                        imbalanceSetType === type &&
                                        styles.selectedSetOptionText,
                                    ]}
                                >
                                    {type === 'set'
                                        ? 'Fixed sets'
                                        : 'Failure sets'}
                                </Text>
                            </Pressable>
                        ))}
                    </View>

                    {/* Select individual set */}

                    <View style={styles.setSelector}>
                        {imbalanceSets.map((set, index) => (
                            <Pressable
                                key={set.name}
                                style={[
                                    styles.setOption,
                                    selectedImbalanceSet === index &&
                                    styles.selectedSetOption,
                                ]}
                                onPress={() => setSelectedImbalanceSet(index)}
                            >
                                <Text
                                    style={[
                                        styles.setOptionText,
                                        selectedImbalanceSet === index &&
                                        styles.selectedSetOptionText,
                                    ]}
                                >
                                    Set {set.index}
                                </Text>
                            </Pressable>
                        ))}
                    </View>

                    {/* Selected set results */}

                    {selectedImbalance ? (
                        <>
                            <Text style={styles.smallDescription}>
                                {imbalanceSetType === 'set' ? 'Fixed' : 'Failure'}{' '}
                                set {selectedImbalance.index}
                            </Text>

                            <View style={styles.statItem}>
                                <Text style={styles.statLabel}>
                                    Average activation asymmetry
                                </Text>

                                <Text style={styles.statValue}>
                                    {selectedImbalance.asymmetry.mean_si_pct != null
                                        ? `${Math.abs(
                                            selectedImbalance.asymmetry.mean_si_pct
                                        ).toFixed(1)}%`
                                        : '–'}
                                </Text>
                            </View>

                            <Text style={styles.sectionLabel}>
                                Average muscle activation
                            </Text>

                            {(['left', 'right'] as const).map(side => {
                                const activation =
                                    selectedImbalance.effort_pct_mvc[side];

                                return (
                                    <View key={side} style={styles.barRow}>
                                        <View style={styles.barHeader}>
                                            <Text style={styles.statLabel}>
                                                {side === 'left'
                                                    ? 'Left arm'
                                                    : 'Right arm'}
                                            </Text>

                                            <Text style={styles.sectionLabel}>
                                                {activation != null
                                                    ? `${activation.toFixed(1)}%`
                                                    : '–'}
                                            </Text>
                                        </View>

                                        {activation != null && (
                                            <View style={styles.barTrack}>
                                                <View
                                                    style={[
                                                        styles.barFill,
                                                        {
                                                            width: `${Math.max(0, activation)
                                                                / activationScale * 100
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
                                Relative to each arm's measured maximum
                                muscle activation.
                            </Text>

                            <View style={styles.sectionDivider} />

                            {/* Imbalance during the set */}

                            <Text style={styles.sectionLabel}>
                                Imbalance during the set
                            </Text>

                            <View style={styles.statsRow}>
                                <View style={styles.statItem}>
                                    <Text style={styles.statLabel}>
                                        Start of set
                                    </Text>

                                    <Text style={styles.statValue}>
                                        {selectedImbalance.asymmetry.si_start_pct != null
                                            ? `${Math.abs(
                                                selectedImbalance.asymmetry.si_start_pct
                                            ).toFixed(1)}%`
                                            : '–'}
                                    </Text>
                                </View>

                                <View style={styles.statItem}>
                                    <Text style={styles.statLabel}>
                                        End of set
                                    </Text>

                                    <Text style={styles.statValue}>
                                        {selectedImbalance.asymmetry.si_end_pct != null
                                            ? `${Math.abs(
                                                selectedImbalance.asymmetry.si_end_pct
                                            ).toFixed(1)}%`
                                            : '–'}
                                    </Text>
                                </View>
                            </View>
                        </>
                    ) : (
                        <Text style={styles.smallDescription}>
                            No results available for this type of set.
                        </Text>
                    )}
                </ExpandableSection>

                <ExpandableSection
                    title="Set performance"
                    icon="bar-chart-outline"
                >
                    <Text>Set performance results</Text>
                </ExpandableSection>

                {__DEV__ && (
                    <ExpandableSection
                        title="Technical details"
                        icon="pulse-outline"
                    >
                        <Text>Calibration and signal quality</Text>
                    </ExpandableSection>
                )}

                <Pressable
                    style={styles.button}
                    onPress={() => router.replace('/')}
                >
                    <Text style={styles.buttonText}>
                        Finish baseline
                    </Text>
                </Pressable>

            </ScrollView>
        </SafeAreaView>
    );
}

const styles = StyleSheet.create({
    container: {
        flex: 1,
        backgroundColor: '#F5F5F5',
    },
    content: {
        padding: 24,
        gap: 20,
        width: '100%',
        maxWidth: 600,
        alignSelf: 'center',
    },
    header: {
        alignItems: 'center',
        gap: 12,
        marginBottom: 8,
    },
    title: {
        fontSize: 28,
        fontWeight: 'bold',
        color: '#222222',
        textAlign: 'center',
    },
    description: {
        fontSize: 16,
        color: '#666666',
        textAlign: 'center',
        lineHeight: 24,
    },
    card: {
        backgroundColor: '#FFFFFF',
        borderRadius: 16,
        padding: 20,
        gap: 12,
    },
    cardTitle: {
        fontSize: 20,
        fontWeight: '600',
        color: '#222222',
    },
    button: {
        backgroundColor: '#3659E3',
        borderRadius: 12,
        padding: 16,
        alignItems: 'center',
    },
    buttonText: {
        color: '#FFFFFF',
        fontSize: 16,
        fontWeight: '600',
    },
    statsRow: {
        flexDirection: 'row',
        gap: 16,
    },
    statItem: {
        flex: 1,
        backgroundColor: '#F5F5F5',
        borderRadius: 12,
        padding: 16,
        gap: 6,
    },
    statValue: {
        fontSize: 30,
        fontWeight: 'bold',
        color: '#222222',
    },
    statLabel: {
        fontSize: 14,
        color: '#666666',
    },
    takeawayRow: {
        flexDirection: 'row',
        alignItems: 'flex-start',
        gap: 12,
        paddingVertical: 8,
    },
    takeawayText: {
        flex: 1,
        fontSize: 15,
        lineHeight: 23,
        color: '#444444',
    },
    sectionLabel: {
        fontSize: 16,
        fontWeight: '600',
        color: '#222222',
    },
    smallDescription: {
        fontSize: 14,
        color: '#666666',
        lineHeight: 21,
    },
    analysisImage: {
        width: '100%',
        height: 300,
        borderRadius: 8,
    },
    barRow: {
        gap: 8,
    },
    barHeader: {
        flexDirection: 'row',
        justifyContent: 'space-between',
        alignItems: 'center',
    },
    barTrack: {
        height: 12,
        backgroundColor: '#DDDDDD',
        borderRadius: 6,
        overflow: 'hidden',
    },
    barFill: {
        height: '100%',
        backgroundColor: '#3659E3',
        borderRadius: 6,
    },
    sectionDivider: {
        height: 1,
        backgroundColor: '#EEEEEE',
        marginVertical: 8,
    },
    setSelector: {
        flexDirection: 'row',
        flexWrap: 'wrap',
        gap: 8,
    },
    setOption: {
        flex: 1,
        minWidth: 75,
        paddingVertical: 12,
        paddingHorizontal: 8,
        backgroundColor: '#F5F5F5',
        borderRadius: 10,
        alignItems: 'center',
    },
    selectedSetOption: {
        backgroundColor: '#3659E3',
    },
    setOptionText: {
        fontSize: 13,
        fontWeight: '600',
        color: '#666666',
    },
    selectedSetOptionText: {
        color: '#FFFFFF',
    },
    overallCard: {
        backgroundColor: '#F5F5F5',
        borderRadius: 12,
        padding: 16,
        gap: 6,
    },
});