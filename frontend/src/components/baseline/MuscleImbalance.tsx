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
export default function MuscleImbalance({
    results,
    expanded,
    onToggle,
}: Props) {
    const [imbalanceSetType, setImbalanceSetType] =
        useState<'set' | 'failure'>('set');

    const [selectedImbalanceSet, setSelectedImbalanceSet] =
        useState(0);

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
        <ExpandableSection
            title="Muscle imbalance"
            icon="scale-outline"
            expanded={expanded}
            onToggle={onToggle}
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

            <SetSelector
                sets={imbalanceSets}
                selectedType={imbalanceSetType}
                selectedSet={selectedImbalanceSet}
                onTypeChange={setImbalanceSetType}
                onSetChange={setSelectedImbalanceSet}
            />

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
    );
}