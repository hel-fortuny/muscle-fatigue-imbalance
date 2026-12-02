import { baselineProtocol } from '@/constants/baselineProtocol';
import { Ionicons } from '@expo/vector-icons';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

export default function BaselineCompleteScreen() {

    const router = useRouter();

    const { sessionId, completedSteps } = useLocalSearchParams<{
        sessionId: string;
        completedSteps: string;
    }>();

    const completed: string[] = completedSteps
        ? JSON.parse(completedSteps)
        : [];

    const totalRecordings = baselineProtocol.length;

    const allCompleted = baselineProtocol.every(
        step => completed.includes(step.id)
    );

    const completionProgress =
        completed.length / totalRecordings * 100;

    const testGroups = [
        {
            title: 'Resting muscle activity',
            ids: ['rest']
        },
        {
            title: 'Maximum contractions',
            ids: baselineProtocol
                .filter(step => step.id.startsWith('mvc_'))
                .map(step => step.id)
        },
        {
            title: 'Light set',
            ids: ['light_set']
        },
        {
            title: 'Fixed sets',
            ids: baselineProtocol
                .filter(step => step.id.startsWith('fixed_set_'))
                .map(step => step.id)
        },
        {
            title: 'Failure sets',
            ids: baselineProtocol
                .filter(step => step.id.startsWith('failure_set_'))
                .map(step => step.id)
        }
    ];

    function handleAnalyse() {
        if (!sessionId) return;

        if (!allCompleted && !__DEV__) return;

        router.push({
            pathname: '/baseline-analysis',
            params: { sessionId }
        });
    }

    return (
        <SafeAreaView style={styles.container}>
            <View style={styles.content}>

                <Text style={styles.subtitle}>
                    Baseline session
                </Text>

                <View style={styles.center}>

                    <View style={[
                        styles.iconCircle,
                        !allCompleted && styles.incompleteCircle
                    ]}>
                        <Ionicons
                            name={allCompleted
                                ? 'checkmark-circle-outline'
                                : 'alert-circle-outline'}
                            size={64}
                            color={allCompleted ? '#16803D' : '#B7791F'}
                        />
                    </View>

                    <Text style={styles.title}>
                        {allCompleted
                            ? 'Baseline complete!'
                            : 'Baseline incomplete'}
                    </Text>

                    <Text style={styles.description}>
                        {allCompleted
                            ? "You have completed your baseline session. Let's analyse your performance."
                            : 'Some recordings are missing from your baseline session.'}
                    </Text>

                </View>

                <View style={styles.card}>
                    <Text style={styles.cardTitle}>
                        Session overview
                    </Text>

                    <Text style={styles.description}>
                        {completed.length} of {totalRecordings} recordings completed
                    </Text>

                    <View style={styles.progressBar}>
                        <View
                            style={[
                                styles.progressFill,
                                { width: `${completionProgress}%` }
                            ]}
                        />
                    </View>

                    {testGroups.map(group => {
                        const completedCount = group.ids.filter(
                            id => completed.includes(id)
                        ).length;

                        const groupComplete =
                            completedCount === group.ids.length;

                        return (
                            <View key={group.title} style={styles.overviewRow}>

                                <Ionicons
                                    name={
                                        groupComplete
                                            ? 'checkmark-circle'
                                            : completedCount > 0
                                                ? 'ellipse'
                                                : 'ellipse-outline'
                                    }
                                    size={22}
                                    color={
                                        groupComplete
                                            ? '#16803D'
                                            : completedCount > 0
                                                ? '#3659E3'
                                                : '#888888'
                                    }
                                />

                                <Text style={styles.overviewText}>
                                    {group.title}
                                </Text>

                                <Text style={styles.groupCount}>
                                    {completedCount}/{group.ids.length}
                                </Text>

                            </View>
                        );
                    })}

                </View>

                <Pressable
                    style={[
                        styles.button,
                        !allCompleted && !__DEV__ && styles.disabledButton
                    ]}
                    onPress={handleAnalyse}
                    disabled={!allCompleted && !__DEV__}
                >
                    <Text style={styles.buttonText}>
                        {!allCompleted && __DEV__
                            ? 'Analyse session (debug)'
                            : 'Analyse session'}
                    </Text>
                </Pressable>
            </View>
        </SafeAreaView >
    );
}

const styles = StyleSheet.create({
    container: {
        flex: 1,
        backgroundColor: '#F5F5F5',
    },
    content: {
        flex: 1,
        padding: 24,
        width: '100%',
        maxWidth: 450,
        alignSelf: 'center',
    },
    subtitle: {
        fontSize: 16,
        color: '#666666',
    },
    center: {
        flex: 1,
        justifyContent: 'center',
        alignItems: 'center',
    },
    iconCircle: {
        width: 110,
        height: 110,
        borderRadius: 55,
        backgroundColor: '#E1F2E6',
        justifyContent: 'center',
        alignItems: 'center',
        marginBottom: 24,
    },
    title: {
        fontSize: 30,
        fontWeight: 'bold',
        color: '#222222',
        textAlign: 'center',
        marginBottom: 16,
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
        marginBottom: 16,
    },
    cardTitle: {
        fontSize: 18,
        fontWeight: 'bold',
        marginBottom: 16,
    },
    overviewRow: {
        flexDirection: 'row',
        alignItems: 'center',
        gap: 12,
        marginBottom: 12,
    },
    overviewText: {
        fontSize: 16,
        color: '#222222',
    },
    button: {
        backgroundColor: '#3659E3',
        borderRadius: 12,
        padding: 16,
        alignItems: 'center',
        marginTop: 16,
    },
    buttonText: {
        color: '#FFFFFF',
        fontSize: 16,
        fontWeight: 'bold',
    },
    sessionId: {
        fontSize: 12,
        color: '#888888',
        textAlign: 'center',
        marginTop: 16,
    },
    progressBar: {
        height: 8,
        backgroundColor: '#DDDDDD',
        borderRadius: 4,
        overflow: 'hidden',
        marginTop: 12,
        marginBottom: 24,
    },
    progressFill: {
        height: '100%',
        backgroundColor: '#3659E3',
        borderRadius: 4,
    },
    groupCount: {
        fontSize: 14,
        color: '#666666',
        marginLeft: 'auto',
    },
    incompleteCircle: {
        backgroundColor: '#FFF0DB',
    },
    disabledButton: {
        backgroundColor: '#CCCCCC',
    },
});