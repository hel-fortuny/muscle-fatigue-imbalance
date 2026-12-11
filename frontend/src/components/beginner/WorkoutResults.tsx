/**
 * Beginner workout results
 *
 * Presents workout analysis using simplified feedback.
 * Analysis data is provided by the shared workout results route.
 */

import { WorkoutAnalysis } from '@/services/api';
import {
    Pressable,
    ScrollView,
    StyleSheet,
    Text,
    View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

type Props = {
    analysis: WorkoutAnalysis;
    onDone: () => void;
};

export default function BeginnerWorkoutResults({
    analysis,
    onDone,
}: Props) {
    const { results } = analysis;
    const reps = results.app.reps;
    const warnings = results.summary.quality.warnings ?? [];

    return (
        <SafeAreaView style={styles.container}>
            <ScrollView showsVerticalScrollIndicator={false}>

                <Text style={styles.title}>
                    Workout complete!
                </Text>

                <Text style={styles.subtitle}>
                    Here is how your set went.
                </Text>

                <View style={styles.card}>
                    <Text style={styles.cardTitle}>
                        Repetitions
                    </Text>

                    <Text style={styles.reps}>
                        {reps.left === reps.right
                            ? `${reps.left}`
                            : `${reps.left} left / ${reps.right} right`}
                    </Text>
                </View>

                <View style={styles.card}>
                    <Text style={styles.cardTitle}>
                        Your feedback
                    </Text>

                    {results.takeaways.map((takeaway, index) => (
                        <Text key={index} style={styles.feedback}>
                            {takeaway}
                        </Text>
                    ))}
                </View>

                {warnings.length > 0 && (
                    <View style={styles.card}>
                        <Text style={styles.cardTitle}>
                            Good to know
                        </Text>

                        {warnings.map((warning, index) => (
                            <Text key={index} style={styles.feedback}>
                                {warning}
                            </Text>
                        ))}
                    </View>
                )}

                <Pressable
                    style={styles.button}
                    onPress={onDone}
                >
                    <Text style={styles.buttonText}>
                        Done
                    </Text>
                </Pressable>

            </ScrollView>
        </SafeAreaView>
    );
}

const styles = StyleSheet.create({
    container: {
        flex: 1,
        backgroundColor: '#ffffff',
        padding: 24,
    },
    title: {
        fontSize: 28,
        fontWeight: '700',
        color: '#222222',
    },
    subtitle: {
        fontSize: 16,
        color: '#64748b',
        marginTop: 8,
        marginBottom: 24,
    },
    card: {
        backgroundColor: '#f5f5f5',
        borderRadius: 16,
        padding: 20,
        marginBottom: 16,
    },
    cardTitle: {
        fontSize: 18,
        fontWeight: '600',
        marginBottom: 12,
    },
    reps: {
        fontSize: 32,
        fontWeight: '700',
        color: '#3659E3',
    },
    feedback: {
        fontSize: 16,
        lineHeight: 24,
        color: '#333333',
        marginBottom: 8,
    },
    button: {
        backgroundColor: '#3659E3',
        padding: 16,
        borderRadius: 12,
        alignItems: 'center',
        marginBottom: 24,
    },
    buttonText: {
        color: '#ffffff',
        fontSize: 16,
        fontWeight: '600',
    },
});