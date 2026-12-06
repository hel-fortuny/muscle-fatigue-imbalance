/**
 * Muscle imbalance analysis component
 *
 * Presents differences in muscle activation between the
 * left and right arm during the baseline session.
 *
 * The component displays:
 * - Overall activation asymmetry and the harder-working side.
 * - Average activation asymmetry for individual exercise sets.
 * - Muscle activation relative to each arm's measured MVC.
 * - Activation asymmetry at the beginning and end of a set.
 *
 * Asymmetry and MVC-normalized activation values are provided
 * by the signal processing pipeline.
 *
 * The frontend is responsible for formatting these values,
 * selecting exercise sets and scaling the visualization bars.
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

export default function MuscleImbalance({
    results,
    expanded,
    onToggle,
}: Props) {

    // Track the selected exercise set type and set index
    const [imbalanceSetType, setImbalanceSetType] =
        useState<'set' | 'failure'>('set');

    const [selectedImbalanceSet, setSelectedImbalanceSet] =
        useState(0);

    // Retrieve the overall asymmetry summary
    const overallAsymmetry = results.summary.asymmetry;

    // Filter exercise sets by the selected type and sort by index
    const imbalanceSets = results.sets
        .filter(set => set.kind === imbalanceSetType)
        .sort((a, b) => a.index - b.index);

    // Retrieve the currently selected exercise set
    const selectedImbalance =
        imbalanceSets[selectedImbalanceSet];

    // Use a shared scale for both activation bars.
    // The minimum scale is 100% MVC, but higher measured
    // activation values are accommodated when necessary.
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

            {/* Overall activation asymmetry across the baseline session */}
            <View style={styles.overallCard}>
                <Text style={styles.statLabel}>
                    Overall activation asymmetry
                </Text>

                {/* Display the magnitude of asymmetry without its sign */}
                <Text style={styles.statValue}>
                    {overallAsymmetry.mean_si_pct != null
                        ? `${Math.abs(overallAsymmetry.mean_si_pct).toFixed(1)}%`
                        : '–'}
                </Text>

                {/* Asymmetry classification provided by the analysis */}
                <Text style={styles.sectionLabel}>
                    {overallAsymmetry.level === 'notable'
                        ? 'Notable imbalance'
                        : overallAsymmetry.level}
                </Text>

                {/* Indicate which arm has higher relative activation */}
                <Text style={styles.smallDescription}>
                    {overallAsymmetry.harder_working_side === 'left'
                        ? 'Higher relative activation in left arm.'
                        : overallAsymmetry.harder_working_side === 'right'
                            ? 'Higher relative activation in right arm.'
                            : 'No dominant side identified.'}
                </Text>
            </View>

            <View style={styles.sectionDivider} />

            {/* Individual exercise set selection */}
            <Text style={styles.sectionLabel}>
                Muscle imbalance by set
            </Text>

            {/* Reusable selector for fixed sets and failure sets */}
            <SetSelector
                sets={imbalanceSets}
                selectedType={imbalanceSetType}
                selectedSet={selectedImbalanceSet}
                onTypeChange={setImbalanceSetType}
                onSetChange={setSelectedImbalanceSet}
            />

            {/* Display analysis results for the selected exercise set */}
            {selectedImbalance ? (
                <>
                    <Text style={styles.smallDescription}>
                        {imbalanceSetType === 'set' ? 'Fixed' : 'Failure'}{' '}
                        set {selectedImbalance.index}
                    </Text>

                    {/* Average asymmetry magnitude for the selected set */}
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

                    {/* Comparison of MVC-normalized muscle activation */}
                    <Text style={styles.sectionLabel}>
                        Average muscle activation
                    </Text>

                    {(['left', 'right'] as const).map(side => {

                        // Retrieve activation relative to the arm's measured MVC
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

                                {/* Visualize activation using a shared scale */}
                                {activation != null && (
                                    <View style={styles.barTrack}>
                                        <View
                                            style={[
                                                styles.barFill,
                                                {
                                                    // Prevent negative bar widths
                                                    width: `${Math.max(0, activation)
                                                        / activationScale * 100}%`,

                                                    // Consistent colors for left and right arms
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

                    {/* Explain the reference used for activation normalization */}
                    <Text style={styles.smallDescription}>
                        Relative to each arm's measured maximum
                        muscle activation.
                    </Text>

                    <View style={styles.sectionDivider} />

                    {/* Compare asymmetry at the beginning and end of the set */}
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
                // Fallback when no results are available for the selected set
                <Text style={styles.smallDescription}>
                    No results available for this type of set.
                </Text>
            )}
        </ExpandableSection>
    );
}