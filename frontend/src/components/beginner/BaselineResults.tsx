/**
 * Beginner baseline results
 *
 * Presents a simplified summary of the baseline assessment.
 * Saving and navigation are handled by the shared route.
 */

import { styles } from '@/components/baseline/resultsStyles';
import { BaselineResults } from '@/types/baselineResults';
import { Ionicons } from '@expo/vector-icons';
import {
    Pressable,
    ScrollView,
    Text,
    View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

type Props = {
    results: BaselineResults;
    finishing: boolean;
    error: string;
    onFinish: () => void;
};

export default function BeginnerBaselineResults({
    results,
    finishing,
    error,
    onFinish,
}: Props) {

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
                        Assessment complete!
                    </Text>

                    <Text style={styles.description}>
                        Your baseline will help us personalise
                        your future workout feedback.
                    </Text>
                </View>

                {/* Simple session overview */}
                <View style={styles.card}>
                    <Text style={styles.cardTitle}>
                        Your assessment
                    </Text>

                    <View style={styles.statsRow}>
                        <View style={styles.statItem}>
                            <Text style={styles.statValue}>
                                {results.sets.length}
                            </Text>

                            <Text style={styles.statLabel}>
                                Exercise sets completed
                            </Text>
                        </View>
                    </View>
                </View>

                {/* Explain the purpose of the baseline */}
                <View style={styles.card}>
                    <Text style={styles.cardTitle}>
                        What's next?
                    </Text>

                    <Text style={styles.description}>
                        Your baseline provides a personal
                        reference for future workouts.
                        We can use it to help you understand
                        changes in muscle activity,
                        fatigue and balance.
                    </Text>
                </View>

                {/* Error feedback */}
                {error !== '' && (
                    <Text style={{ color: '#B91C1C' }}>
                        {error}
                    </Text>
                )}

                {/* Save baseline completion */}
                <Pressable
                    style={[
                        styles.button,
                        finishing && { opacity: 0.6 },
                    ]}
                    onPress={onFinish}
                    disabled={finishing}
                >
                    <Text style={styles.buttonText}>
                        {finishing
                            ? 'Saving...'
                            : 'Finish baseline'}
                    </Text>
                </Pressable>

            </ScrollView>
        </SafeAreaView>
    );
}