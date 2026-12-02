import ExpandableSection from '@/components/ExpandableSection';
import { getBaselineResults } from '@/services/resultsStorage';
import { BaselineResults } from '@/types/baselineResults';
import { Ionicons } from '@expo/vector-icons';
import { markBaselineCompleted } from '@/services/userStorage';
import { styles } from '@/components/baseline/resultsStyles';
import FatigueAnalysis from '@/components/baseline/FatigueAnalysis';
import MuscleImbalance from '@/components/baseline/MuscleImbalance';
import SetPerformance from '@/components/baseline/SetPerformance';
import {
    Pressable,
    ScrollView,
    Text,
    View
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useState } from 'react';
import { useLocalSearchParams, useRouter } from 'expo-router';

type SectionId =
    | 'fatigue'
    | 'imbalance'
    | 'performance'
    | 'technical';

export default function BaselineResultsScreen() {
    const router = useRouter();
    const { sessionId } = useLocalSearchParams<{ sessionId: string }>();
    const results = getBaselineResults() as BaselineResults | null;
    const [expandedSection, setExpandedSection] =
        useState<SectionId | null>(null);
    const [finishing, setFinishing] = useState(false);
    const [error, setError] = useState('');

    function toggleSection(section: SectionId) {
        setExpandedSection(previous =>
            previous === section ? null : section
        );
    }

    function returnToHome() {
        if (router.canDismiss()) {
            router.dismissAll();
        }

        router.replace('/');
    }

    async function finishBaseline() {
        if (finishing) return;

        if (!sessionId) {
            setError('Session ID is missing.');
            return;
        }

        setFinishing(true);
        setError('');

        try {
            await markBaselineCompleted(sessionId);
            returnToHome();
        } catch {
            setError('Could not save baseline status. Please try again.');
        } finally {
            setFinishing(false);
        }
    }


    if (!results) {
        return (
            <SafeAreaView style={styles.container}>
                <View style={styles.content}>
                    <Text style={styles.title}>
                        No results available
                    </Text>

                    <Pressable
                        style={styles.button}
                        onPress={returnToHome}
                    >
                        <Text style={styles.buttonText}>
                            Return to Home
                        </Text>
                    </Pressable>
                </View>
            </SafeAreaView>
        );
    }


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

                <FatigueAnalysis
                    results={results}
                    expanded={expandedSection === 'fatigue'}
                    onToggle={() => toggleSection('fatigue')}
                />

                <MuscleImbalance
                    results={results}
                    expanded={expandedSection === 'imbalance'}
                    onToggle={() => toggleSection('imbalance')}
                />

                <SetPerformance
                    results={results}
                    expanded={expandedSection === 'performance'}
                    onToggle={() => toggleSection('performance')}
                />

                {__DEV__ && (
                    <ExpandableSection
                        title="Technical details"
                        icon="pulse-outline"
                        expanded={expandedSection === 'technical'}
                        onToggle={() => toggleSection('technical')}
                    >
                        <Text>Calibration and signal quality</Text>
                    </ExpandableSection>
                )}

                {error !== '' && (
                    <Text style={{ color: '#B91C1C' }}>
                        {error}
                    </Text>
                )}

                <Pressable
                    style={[
                        styles.button,
                        finishing && { opacity: 0.6 },
                    ]}
                    onPress={finishBaseline}
                    disabled={finishing}
                >
                    <Text style={styles.buttonText}>
                        {finishing ? 'Saving...' : 'Finish baseline'}
                    </Text>
                </Pressable>

            </ScrollView>
        </SafeAreaView>
    );
}
