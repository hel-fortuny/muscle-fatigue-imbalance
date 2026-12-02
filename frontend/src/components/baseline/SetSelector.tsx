import { Pressable, Text, View } from 'react-native';
import { styles } from './resultsStyles';
import { BaselineResults } from '@/types/baselineResults';

type Props = {
    sets: BaselineResults['sets'];
    selectedType: 'set' | 'failure';
    selectedSet: number;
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
            {/* Select set type */}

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

            {/* Select individual set */}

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