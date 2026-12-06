/**
 * Set selector component
 *
 * Reusable UI component for selecting an exercise set type
 * (fixed or failure) and an individual set within that type.
 *
 * Used by the muscle imbalance and set performance components.
 *
 * The selection state is managed by the parent component
 * and updated through callback functions.
 *
 * When the set type changes, the selected set index is reset
 * to zero to select the first available set of the new type.
 */

import { Pressable, Text, View } from 'react-native';
import { styles } from './resultsStyles';
import { BaselineResults } from '@/types/baselineResults';

// Component properties
type Props = {
    // Available exercise sets for the selected type
    sets: BaselineResults['sets'];

    // Current selection managed by the parent component
    selectedType: 'set' | 'failure';
    selectedSet: number;

    // Callbacks for updating the parent's selection state
    onTypeChange: (type: 'set' | 'failure') => void;
    onSetChange: (index: number) => void;
};

export default function SetSelector({
    sets,
    selectedType,
    selectedSet,
    onTypeChange,
    onSetChange,
}: Props) {
    return (
        <>
            {/* Exercise set type selection */}
            <View style={styles.setSelector}>
                {(['set', 'failure'] as const).map(type => (
                    <Pressable
                        key={type}
                        style={[
                            styles.setOption,
                            selectedType === type &&
                            styles.selectedSetOption,
                        ]}
                        onPress={() => {
                            // Update the set type and reset the set index
                            onTypeChange(type);
                            onSetChange(0);
                        }}
                    >
                        <Text
                            style={[
                                styles.setOptionText,
                                selectedType === type &&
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

            {/* Individual set selection within the selected type */}
            <View style={styles.setSelector}>
                {sets.map((set, index) => (
                    <Pressable
                        key={set.name}
                        style={[
                            styles.setOption,
                            selectedSet === index &&
                            styles.selectedSetOption,
                        ]}
                        onPress={() => onSetChange(index)}
                    >
                        <Text
                            style={[
                                styles.setOptionText,
                                selectedSet === index &&
                                styles.selectedSetOptionText,
                            ]}
                        >
                            Set {set.index}
                        </Text>
                    </Pressable>
                ))}
            </View>
        </>
    );
}