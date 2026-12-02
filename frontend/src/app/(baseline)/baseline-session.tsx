import { baselineProtocol } from '@/constants/baselineProtocol';
import {
    cancelRecording,
    cancelSession,
    discardRecording,
    saveRecordingAnswer,
    startRecording, stopRecording
} from '@/services/api';
import { Ionicons } from '@expo/vector-icons';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { Modal, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import Svg, { Circle } from 'react-native-svg';

export default function BaselineSessionScreen() {
    const router = useRouter();
    const { sessionId } = useLocalSearchParams<{
        sessionId: string;
    }>();

    const [stepIndex, setStepIndex] = useState(0);
    const [showExitModal, setShowExitModal] = useState(false);
    const [recording, setRecording] = useState(false);
    const [recordingComplete, setRecordingComplete] = useState(false);
    const [elapsedSeconds, setElapsedSeconds] = useState(0);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');
    const [quality, setQuality] = useState<'OK' | 'redo' | null>(null);
    const [resting, setResting] = useState(false);
    const [restRemaining, setRestRemaining] = useState(0);
    const [showQuestion, setShowQuestion] = useState(false);
    const [selectedAnswer, setSelectedAnswer] = useState<string | null>(null);
    const [answers, setAnswers] = useState<Record<string, string>>({});
    const [completedSteps, setCompletedSteps] = useState<string[]>([]);
    const [recordingId, setRecordingId] = useState<string | null>(null);
    const [qualityIssues, setQualityIssues] = useState<string[]>([]);

    useEffect(() => {
        if (!recording) return;

        const startTime = Date.now();

        const interval = setInterval(() => {
            setElapsedSeconds(
                Math.floor((Date.now() - startTime) / 1000)
            );
        }, 250);

        return () => clearInterval(interval);
    }, [recording]);

    useEffect(() => {
        if (!resting || restRemaining === 0) return;

        const interval = setInterval(() => {
            setRestRemaining((previous) =>
                Math.max(0, previous - 1)
            );
        }, 1000);

        return () => clearInterval(interval);
    }, [resting, restRemaining]);

    const currentStep = baselineProtocol[stepIndex];
    const totalSteps = baselineProtocol.length;
    const preparationSeconds = currentStep.preparationSeconds ?? 0;
    const cooldownSeconds = currentStep.cooldownSeconds ?? 0;
    const radius = 100;
    const circumference = 2 * Math.PI * radius;
    const restProgress = currentStep.restSeconds > 0
        ? restRemaining / currentStep.restSeconds
        : 0;

    const strokeDashoffset = circumference * (1 - restProgress);

    const totalRecordingSeconds =
        preparationSeconds +
        currentStep.durationSeconds +
        cooldownSeconds;

    const isPreparing =
        recording && elapsedSeconds < preparationSeconds;

    const isPerforming =
        recording &&
        elapsedSeconds >= preparationSeconds &&
        elapsedSeconds < preparationSeconds + currentStep.durationSeconds;

    const isCoolingDown =
        recording &&
        cooldownSeconds > 0 &&
        elapsedSeconds >= preparationSeconds + currentStep.durationSeconds;

    const countdownSeconds = isPreparing
        ? preparationSeconds - elapsedSeconds
        : isPerforming
            ? preparationSeconds + currentStep.durationSeconds - elapsedSeconds
            : isCoolingDown
                ? Math.max(0, totalRecordingSeconds - elapsedSeconds)
                : 0;

    const progress = ((stepIndex + 1) / totalSteps) * 100;

    async function handleStart() {
        if (loading || recording) return;

        setLoading(true);
        setError('');

        try {
            if (!sessionId) {
                throw new Error('No session ID found.');
            }

            const response = await startRecording(
                sessionId,
                currentStep.id,
                currentStep.weightKg
            );

            setRecordingId(response.recording_id);

            setElapsedSeconds(0);
            setRecordingComplete(false);
            setRecording(true);

        } catch {
            setError('Could not start recording. Please try again.');
        } finally {
            setLoading(false);
        }
    }

    async function handleStop() {
        if (loading || !recording) return;

        setLoading(true);
        setError('');

        try {
            const result = await stopRecording(sessionId);

            setRecording(false);
            setRecordingComplete(true);
            setQuality(result.quality.ok ? 'OK' : 'redo');
            setQualityIssues(result.quality.issues);

            if (result.quality.ok) {
                setCompletedSteps(previous =>
                    previous.includes(currentStep.id)
                        ? previous
                        : [...previous, currentStep.id]
                );
            }

            console.log('Recording result:', result);

        } catch {
            setError('Could not stop recording. Please try again.');
        } finally {
            setLoading(false);
        }
    }

    async function handleCancelRecording() {
        if (loading || !recording) return;

        setLoading(true);
        setError('');

        try {
            await cancelRecording(sessionId);

            setRecording(false);
            setRecordingComplete(false);
            setElapsedSeconds(0);
            setQuality(null);
            setQualityIssues([]);
            setRecordingId(null);

        } catch {
            setError('Could not cancel recording. Please try again.');
        } finally {
            setLoading(false);
        }
    }

    useEffect(() => {
        if (
            recording &&
            !loading &&
            currentStep.autoStop &&
            elapsedSeconds >= totalRecordingSeconds
        ) {
            void handleStop();
        }
    }, [recording, loading, elapsedSeconds, currentStep, totalRecordingSeconds]);

    function handleNext() {
        if (!recordingComplete || recording || loading || quality !== 'OK') return;

        if (currentStep.restSeconds > 0 && (!resting || restRemaining > 0)) return;

        setRecordingComplete(false);
        setElapsedSeconds(0);
        setQuality(null);
        setError('');
        setResting(false);
        setRestRemaining(0);

        if (stepIndex < totalSteps - 1) {
            setStepIndex(stepIndex + 1);
        } else {
            router.push({
                pathname: '/baseline-complete',
                params: {
                    sessionId,
                    completedSteps: JSON.stringify(completedSteps)
                }
            });
        }
    }

    function handleSkipStep() {
        if (recording || loading) return;

        setRecordingComplete(false);
        setElapsedSeconds(0);
        setQuality(null);
        setError('');
        setResting(false);
        setRestRemaining(0);
        setShowQuestion(false);
        setSelectedAnswer(null);

        if (stepIndex < totalSteps - 1) {
            setStepIndex(stepIndex + 1);
        }
    }

    function handlePreviousStep() {
        if (recording || loading || stepIndex === 0) return;

        setRecordingComplete(false);
        setElapsedSeconds(0);
        setQuality(null);
        setError('');
        setResting(false);
        setRestRemaining(0);
        setShowQuestion(false);
        setSelectedAnswer(null);

        setStepIndex(stepIndex - 1);
    }

    async function handleRedo() {
        if (recording || loading || !recordingId) return;

        setLoading(true);
        setError('');

        try {
            await discardRecording(sessionId, recordingId);

            setRecordingComplete(false);
            setElapsedSeconds(0);
            setQuality(null);
            setQualityIssues([]);
            setRecordingId(null);

            setCompletedSteps(previous =>
                previous.filter(id => id !== currentStep.id)
            );

        } catch {
            setError('Could not discard recording. Please try again.');
        } finally {
            setLoading(false);
        }
    }

    function handleStartRest() {
        if (recording || loading || quality !== 'OK') return;

        setRestRemaining(currentStep.restSeconds);
        setResting(true);
    }

    function handleShowQuestion() {
        setSelectedAnswer(null);
        setShowQuestion(true);
    }

    async function handleSubmitAnswer() {
        if (selectedAnswer === null || !recordingId || loading) return;

        setLoading(true);
        setError('');

        try {
            await saveRecordingAnswer(
                sessionId,
                recordingId,
                Number(selectedAnswer)
            );

            setAnswers(previous => ({
                ...previous,
                [currentStep.id]: selectedAnswer,
            }));

            setShowQuestion(false);

            if (currentStep.restSeconds > 0) {
                handleStartRest();
            } else {
                handleNext();
            }

        } catch {
            setError('Could not save your answer. Please try again.');
        } finally {
            setLoading(false);
        }
    }

    async function handleExit() {
        if (loading) return;

        setLoading(true);
        setError('');

        try {
            await cancelSession(sessionId);

            setRecording(false);
            setRecordingId(null);

            setShowExitModal(false);
            router.dismissAll();
            router.replace('/');

        } catch {
            setShowExitModal(false);
            setError('Could not cancel session. Please try again.');
        } finally {
            setLoading(false);
        }
    }

    const exitModal = (
        <Modal
            visible={showExitModal}
            transparent
            animationType="fade"
            onRequestClose={() => setShowExitModal(false)}
        >
            <View style={styles.modalOverlay}>
                <View style={styles.modalCard}>

                    <Text style={styles.modalTitle}>
                        Exit baseline session?
                    </Text>

                    <Text style={styles.description}>
                        Your baseline session is incomplete.
                        If you exit now, you will need to restart the session.
                    </Text>

                    <Pressable
                        style={styles.button}
                        onPress={() => setShowExitModal(false)}
                    >
                        <Text style={styles.buttonText}>
                            Continue session
                        </Text>
                    </Pressable>

                    <Pressable
                        style={styles.exitButton}
                        onPress={handleExit}
                        disabled={loading}
                    >
                        <Text style={styles.exitButtonText}>
                            {loading ? 'Exiting...' : 'Exit session'}
                        </Text>
                    </Pressable>

                </View>
            </View>
        </Modal>
    );

    const debugControls = (
        __DEV__ && !recording && !loading && (
            <View style={styles.debugRow}>

                <Pressable
                    style={[
                        styles.skipButton,
                        styles.debugButton,
                        stepIndex === 0 && styles.debugDisabled
                    ]}
                    onPress={handlePreviousStep}
                    disabled={stepIndex === 0}
                >
                    <Text style={styles.skipButtonText}>
                        ← Previous step
                    </Text>
                </Pressable>

                <Pressable
                    style={[
                        styles.skipButton,
                        styles.debugButton,
                        stepIndex === totalSteps - 1 &&
                        styles.debugDisabled
                    ]}
                    onPress={handleSkipStep}
                    disabled={stepIndex === totalSteps - 1}
                >
                    <Text style={styles.skipButtonText}>
                        Skip step →
                    </Text>
                </Pressable>

            </View>
        )
    );

    if (showQuestion) {
        return (
            <SafeAreaView style={styles.container}>
                {exitModal}
                <View style={styles.restContent}>

                    <View style={styles.restHeader}>
                        <Text style={styles.subtitle}>
                            Baseline session
                        </Text>

                        <Pressable
                            onPress={() => setShowExitModal(true)}
                        >
                            <Ionicons
                                name="close"
                                size={28}
                                color="#666666"
                            />
                        </Pressable>
                    </View>

                    <View style={styles.restCenter}>

                        <Ionicons
                            name="chatbubble-outline"
                            size={48}
                            color="#3659E3"
                        />

                        <Text style={styles.questionTitle}>
                            How did that feel?
                        </Text>

                        <Text style={styles.questionDescription}>
                            How many more repetitions do you think
                            you could have completed?
                        </Text>

                        <View style={styles.answerGrid}>
                            {['0', '1', '2', '3', '4', '5'].map(answer => (
                                <Pressable
                                    key={answer}
                                    style={[
                                        styles.answerButton,
                                        selectedAnswer === answer &&
                                        styles.selectedAnswerButton
                                    ]}
                                    onPress={() => setSelectedAnswer(answer)}
                                >
                                    <Text style={[
                                        styles.answerText,
                                        selectedAnswer === answer &&
                                        styles.selectedAnswerText
                                    ]}>
                                        {answer}
                                    </Text>
                                </Pressable>
                            ))}
                        </View>

                        <Text style={styles.description}>
                            Repetitions remaining
                        </Text>

                    </View>

                    {error !== '' && (
                        <Text style={{ color: '#B91C1C', marginBottom: 12 }}>
                            {error}
                        </Text>
                    )}
                    <Pressable
                        style={[
                            styles.button,
                            selectedAnswer === null &&
                            styles.restDisabledButton
                        ]}
                        onPress={handleSubmitAnswer}
                        disabled={selectedAnswer === null || loading}
                    >
                        <Text style={styles.buttonText}>
                            {loading ? 'Saving answer...' : 'Continue'}
                        </Text>
                    </Pressable>

                </View>
            </SafeAreaView>
        );
    }

    if (resting) {
        return (
            <SafeAreaView style={styles.container}>
                {exitModal}
                <View style={styles.restContent}>

                    <View style={styles.restHeader}>
                        <Text style={styles.subtitle}>
                            Baseline session
                        </Text>

                        <Pressable
                            onPress={() => setShowExitModal(true)}
                            disabled={loading}
                        >
                            <Ionicons
                                name="close"
                                size={28}
                                color="#666666"
                            />
                        </Pressable>
                    </View>

                    <View style={styles.restCenter}>
                        <Text style={styles.restTitle}>
                            {restRemaining > 0
                                ? 'Take a break'
                                : 'Ready to continue?'}
                        </Text>

                        <View style={styles.restCircle}>
                            <Svg
                                width={220}
                                height={220}
                                viewBox="0 0 220 220"
                                style={StyleSheet.absoluteFillObject}
                            >
                                <Circle
                                    cx={110}
                                    cy={110}
                                    r={radius}
                                    stroke="#DDDDDD"
                                    strokeWidth={8}
                                    fill="none"
                                />

                                {restRemaining > 0 && (
                                    <Circle
                                        cx={110}
                                        cy={110}
                                        r={radius}
                                        stroke="#3659E3"
                                        strokeWidth={8}
                                        fill="none"
                                        strokeDasharray={`${circumference} ${circumference}`}
                                        strokeDashoffset={strokeDashoffset}
                                        strokeLinecap="round"
                                        transform="rotate(-90 110 110)"
                                    />
                                )}
                            </Svg>

                            <Text style={styles.restTimer}>
                                {String(Math.floor(restRemaining / 60)).padStart(2, '0')}:
                                {String(restRemaining % 60).padStart(2, '0')}
                            </Text>

                            <Text style={styles.description}>
                                Remaining
                            </Text>
                        </View>

                        <Text style={styles.restDescription}>
                            {restRemaining > 0
                                ? 'Relax your muscles before the next test.'
                                : 'Rest completed. You are ready for the next test.'}
                        </Text>
                    </View>

                    <View style={styles.card}>
                        <Text style={styles.upNext}>
                            UP NEXT
                        </Text>

                        <Text style={styles.cardTitle}>
                            {baselineProtocol[stepIndex + 1]?.title
                                ?? 'Session complete'}
                        </Text>
                    </View>

                    <Pressable
                        style={[
                            styles.button,
                            restRemaining > 0 && styles.restDisabledButton
                        ]}
                        onPress={handleNext}
                        disabled={restRemaining > 0 || loading}
                    >
                        <Text style={styles.buttonText}>
                            Next step
                        </Text>
                    </Pressable>

                    {__DEV__ && restRemaining > 0 && (
                        <Pressable
                            style={styles.skipButton}
                            onPress={() => setRestRemaining(0)}
                        >
                            <Text style={styles.skipButtonText}>
                                Skip rest (debug)
                            </Text>
                        </Pressable>
                    )}

                </View>
            </SafeAreaView>
        );
    }

    return (
        <SafeAreaView style={styles.container}>
            {exitModal}
            <ScrollView contentContainerStyle={styles.content}>

                <View style={styles.header}>
                    <Text style={styles.subtitle}>Baseline session</Text>

                    <Pressable
                        onPress={() => setShowExitModal(true)}
                        disabled={loading}
                    >
                        <Ionicons name="close" size={28} color="#666666" />
                    </Pressable>
                </View>

                <Text style={styles.description}>
                    Session ID: {sessionId}
                </Text>

                <Text style={styles.stepCounter}>
                    Step {stepIndex + 1} of {totalSteps}
                </Text>

                <View style={styles.progressBar}>
                    <View
                        style={[
                            styles.progressFill,
                            { width: `${progress}%` }
                        ]}
                    />
                </View>

                <Text style={styles.title}>
                    {currentStep.title}
                </Text>

                <View style={styles.card}>
                    <Text style={styles.cardTitle}>Instructions</Text>

                    <Text style={styles.description}>
                        {currentStep.instruction}
                    </Text>
                </View>

                <View style={styles.card}>
                    <Text style={styles.cardTitle}>Test details</Text>

                    <Text style={styles.description}>
                        Target duration: {currentStep.durationSeconds} seconds
                    </Text>

                    {currentStep.weightKg !== undefined && (
                        <Text style={styles.description}>
                            Weight: {currentStep.weightKg} kg
                        </Text>
                    )}

                    {currentStep.reps !== undefined && (
                        <Text style={styles.description}>
                            Repetitions: {currentStep.reps}
                        </Text>
                    )}

                    {currentStep.restSeconds > 0 && (
                        <Text style={styles.description}>
                            Rest afterwards: {currentStep.restSeconds} seconds
                        </Text>
                    )}
                </View>

                <View style={styles.card}>
                    <Text style={styles.cardTitle}>Recording</Text>

                    {recording && preparationSeconds > 0 ? (
                        <>
                            <Text style={styles.phaseText}>
                                {isPreparing
                                    ? 'Get ready'
                                    : isCoolingDown
                                        ? 'Relax'
                                        : 'Contract now!'}
                            </Text>

                            <Text style={styles.timer}>
                                {countdownSeconds}
                            </Text>
                        </>
                    ) : (
                        <Text style={styles.timer}>
                            {String(Math.floor(elapsedSeconds / 60)).padStart(2, '0')}:
                            {String(elapsedSeconds % 60).padStart(2, '0')}
                        </Text>
                    )}

                    <Text style={styles.description}>
                        {recording
                            ? 'Recording in progress...'
                            : recordingComplete
                                ? 'Recording completed'
                                : 'Ready to record'}
                    </Text>
                </View>


                {recordingComplete && quality === 'OK' && (
                    <View style={styles.card}>
                        <Text style={styles.qualitySuccess}>
                            Signal quality: OK
                        </Text>

                        <Text style={styles.description}>
                            Recording saved successfully.
                        </Text>
                    </View>
                )}

                {recordingComplete && quality === 'redo' && (
                    <View style={styles.card}>
                        <Text style={styles.qualityWarning}>
                            Poor signal quality
                        </Text>

                        {qualityIssues.map((issue, index) => (
                            <Text key={index} style={styles.qualityIssue}>
                                • {issue}
                            </Text>
                        ))}

                        <Text style={styles.description}>
                            Check your electrodes and sensors and try again.
                        </Text>
                    </View>
                )}

                {error !== '' && (
                    <Text style={styles.errorText}>{error}</Text>
                )}
                {!recording && !recordingComplete && (
                    <Pressable
                        style={styles.button}
                        onPress={handleStart}
                        disabled={loading}
                    >
                        <Text style={styles.buttonText}>
                            {loading ? 'Starting...' : 'Start recording'}
                        </Text>
                    </Pressable>
                )}

                {recording && (
                    <Pressable
                        style={[styles.button, styles.stopButton]}
                        onPress={
                            currentStep.autoStop
                                ? handleCancelRecording
                                : handleStop
                        }
                        disabled={loading}
                    >
                        <Text style={styles.buttonText}>
                            {currentStep.autoStop
                                ? (loading ? 'Cancelling...' : 'Cancel recording')
                                : (loading ? 'Stopping...' : 'Stop recording')}
                        </Text>
                    </Pressable>
                )}

                {recordingComplete && quality === 'OK' &&
                    currentStep.askQuestion && (
                        <Pressable
                            style={styles.button}
                            onPress={handleShowQuestion}
                            disabled={loading}
                        >
                            <Text style={styles.buttonText}>
                                Continue
                            </Text>
                        </Pressable>
                    )}

                {recordingComplete && quality === 'OK' &&
                    !currentStep.askQuestion &&
                    currentStep.restSeconds > 0 && !resting && (
                        <Pressable
                            style={styles.button}
                            onPress={handleStartRest}
                            disabled={loading}
                        >
                            <Text style={styles.buttonText}>
                                Start rest
                            </Text>
                        </Pressable>
                    )}

                {recordingComplete && quality === 'OK' &&
                    !currentStep.askQuestion &&
                    (currentStep.restSeconds === 0 ||
                        (resting && restRemaining === 0)) && (
                        <Pressable
                            style={styles.button}
                            onPress={handleNext}
                            disabled={loading}
                        >
                            <Text style={styles.buttonText}>
                                {stepIndex === totalSteps - 1
                                    ? 'Finish session'
                                    : 'Next step'}
                            </Text>
                        </Pressable>
                    )}

                {recordingComplete && quality === 'redo' && (
                    <Pressable
                        style={styles.button}
                        onPress={handleRedo}
                        disabled={loading}
                    >
                        <Text style={styles.buttonText}>
                            Redo recording
                        </Text>
                    </Pressable>
                )}

                {debugControls}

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
        width: '100%',
        maxWidth: 450,
        alignSelf: 'center',
    },
    subtitle: {
        fontSize: 16,
        color: '#666666',
        marginTop: 16,
    },
    stepCounter: {
        fontSize: 14,
        color: '#3659E3',
        fontWeight: '600',
        marginTop: 8,
        marginBottom: 12,
    },
    progressBar: {
        height: 8,
        backgroundColor: '#DDDDDD',
        borderRadius: 4,
        overflow: 'hidden',
        marginBottom: 28,
    },
    progressFill: {
        height: '100%',
        backgroundColor: '#3659E3',
        borderRadius: 4,
    },
    title: {
        fontSize: 28,
        fontWeight: 'bold',
        color: '#222222',
        marginBottom: 24,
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
        color: '#222222',
        marginBottom: 12,
    },
    description: {
        fontSize: 16,
        color: '#666666',
        lineHeight: 24,
        marginBottom: 4,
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
    header: {
        flexDirection: 'row',
        justifyContent: 'space-between',
        alignItems: 'center',
        marginTop: 16,
    },
    modalOverlay: {
        flex: 1,
        backgroundColor: 'rgba(0, 0, 0, 0.5)',
        justifyContent: 'center',
        alignItems: 'center',
        padding: 24,
    },
    modalCard: {
        backgroundColor: '#FFFFFF',
        borderRadius: 16,
        padding: 24,
        width: '100%',
        maxWidth: 400,
    },
    modalTitle: {
        fontSize: 22,
        fontWeight: 'bold',
        marginBottom: 16,
    },
    exitButton: {
        padding: 16,
        alignItems: 'center',
        marginTop: 8,
    },
    exitButtonText: {
        color: '#B91C1C',
        fontSize: 16,
        fontWeight: '600',
    },
    timer: {
        fontSize: 48,
        fontWeight: 'bold',
        textAlign: 'center',
        color: '#222222',
        marginVertical: 16,
        fontVariant: ['tabular-nums'],
    },
    stopButton: {
        backgroundColor: '#C83D3D',
    },
    errorText: {
        color: '#C83D3D',
        marginTop: 12,
    },
    qualitySuccess: {
        fontSize: 18,
        fontWeight: 'bold',
        color: '#16803D',
        marginBottom: 8,
    },
    qualityWarning: {
        fontSize: 18,
        fontWeight: 'bold',
        color: '#C83D3D',
        marginBottom: 8,
    },
    phaseText: {
        fontSize: 24,
        fontWeight: 'bold',
        textAlign: 'center',
        color: '#3659E3',
        marginTop: 12,
    },
    restContent: {
        flex: 1,
        padding: 24,
        width: '100%',
        maxWidth: 450,
        alignSelf: 'center',
    },
    restHeader: {
        flexDirection: 'row',
        justifyContent: 'space-between',
        alignItems: 'center',
    },
    restCenter: {
        flex: 1,
        justifyContent: 'center',
        alignItems: 'center',
    },
    restTitle: {
        fontSize: 28,
        fontWeight: 'bold',
        color: '#222222',
        marginBottom: 32,
        textAlign: 'center',
    },
    restCircle: {
        width: 220,
        height: 220,
        borderRadius: 110,
        justifyContent: 'center',
        alignItems: 'center',
        backgroundColor: '#FFFFFF',
        position: 'relative',
    },
    restTimer: {
        fontSize: 48,
        fontWeight: 'bold',
        color: '#222222',
        fontVariant: ['tabular-nums'],
    },
    restDescription: {
        fontSize: 16,
        color: '#666666',
        textAlign: 'center',
        marginTop: 24,
        lineHeight: 24,
    },
    upNext: {
        fontSize: 12,
        fontWeight: '600',
        color: '#666666',
        marginBottom: 8,
    },
    restDisabledButton: {
        backgroundColor: '#CCCCCC',
    },
    questionTitle: {
        fontSize: 28,
        fontWeight: 'bold',
        color: '#222222',
        textAlign: 'center',
        marginTop: 24,
        marginBottom: 16,
    },
    questionDescription: {
        fontSize: 16,
        color: '#666666',
        textAlign: 'center',
        lineHeight: 24,
        marginBottom: 32,
    },
    answerGrid: {
        flexDirection: 'row',
        flexWrap: 'wrap',
        justifyContent: 'center',
        gap: 12,
        width: '100%',
        marginBottom: 16,
    },
    answerButton: {
        width: '29%',
        height: 80,
        backgroundColor: '#FFFFFF',
        borderRadius: 12,
        borderWidth: 1,
        borderColor: '#DDDDDD',
        justifyContent: 'center',
        alignItems: 'center',
    },
    selectedAnswerButton: {
        backgroundColor: '#3659E3',
        borderColor: '#3659E3',
    },
    answerText: {
        fontSize: 28,
        fontWeight: 'bold',
        color: '#222222',
    },
    selectedAnswerText: {
        color: '#FFFFFF',
    },
    skipButton: {
        marginTop: 24,
        padding: 12,
        alignItems: 'center',
        borderWidth: 1,
        borderColor: '#AAAAAA',
        borderStyle: 'dashed',
        borderRadius: 12,
    },
    skipButtonText: {
        color: '#888888',
        fontSize: 14,
    },
    debugRow: {
        flexDirection: 'row',
        gap: 12,
        marginTop: 24,
    },
    debugButton: {
        flex: 1,
        marginTop: 0,
    },
    debugDisabled: {
        opacity: 0.3,
    },
    qualityIssue: {
        fontSize: 14,
        color: '#B45309',
        marginTop: 6,
    },
});