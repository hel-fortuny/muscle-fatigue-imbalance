/**
 * Baseline session screen
 *
 * Guides the user through the configured baseline measurement protocol.
 * Manages recording phases, quality feedback, rest periods, repetitions
 * in reserve (RIR), and progression between measurement steps.
 * Recording operations are delegated to the API service, which currently
 * supports the prototype's demo flow.
 * Development-only controls allow steps and rest periods to be skipped.
 *
 *  * Repetitions in Reserve (RIR):
 * A subjective measure of perceived effort, representing how many
 * additional repetitions the user estimates they could have performed
 * before reaching muscular failure.
 *
 * A value of 0 indicates that no additional repetitions could have
 * been completed, while higher values indicate remaining capacity.
 *
 * RIR is collected after selected sets and can be used to compare
 * perceived effort with sensor-based indicators of muscle fatigue.
 */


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
    // Session identifier passed from the sensor connection screen
    const { sessionId } = useLocalSearchParams<{
        sessionId: string;
    }>();

    // Protocol progression and exit confirmation
    const [stepIndex, setStepIndex] = useState(0);
    const [showExitModal, setShowExitModal] = useState(false);
    // Recording lifecycle and elapsed time
    const [recording, setRecording] = useState(false);
    const [recordingComplete, setRecordingComplete] = useState(false);
    const [elapsedSeconds, setElapsedSeconds] = useState(0);
    // Request state and recording quality feedback
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');
    const [quality, setQuality] = useState<'OK' | 'redo' | null>(null);
    // Rest period state
    const [resting, setResting] = useState(false);
    const [restRemaining, setRestRemaining] = useState(0);
    // Repetitions-in-reserve questionnaire state
    const [showQuestion, setShowQuestion] = useState(false);
    const [selectedAnswer, setSelectedAnswer] = useState<string | null>(null);
    // Completed steps and recording metadata
    const [completedSteps, setCompletedSteps] = useState<string[]>([]);
    const [recordingId, setRecordingId] = useState<string | null>(null);
    const [qualityIssues, setQualityIssues] = useState<string[]>([]);

    // Track elapsed recording time locally using wall-clock time
    // Automatically stop timed tests when their configured duration is reached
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

    // Count down the rest period and clean up the interval
    useEffect(() => {
        if (!resting || restRemaining === 0) return;

        const interval = setInterval(() => {
            setRestRemaining((previous) =>
                Math.max(0, previous - 1)
            );
        }, 1000);

        return () => clearInterval(interval);
    }, [resting, restRemaining]);

    // Read the current test configuration from the baseline protocol
    const currentStep = baselineProtocol[stepIndex];
    const totalSteps = baselineProtocol.length;
    const preparationSeconds = currentStep.preparationSeconds ?? 0;
    const cooldownSeconds = currentStep.cooldownSeconds ?? 0;
    // Circular rest timer geometry and progress
    const radius = 100;
    const circumference = 2 * Math.PI * radius;
    const restProgress = currentStep.restSeconds > 0
        ? restRemaining / currentStep.restSeconds
        : 0;

    const strokeDashoffset = circumference * (1 - restProgress);

    // Total recording duration including preparation and cooldown
    const totalRecordingSeconds =
        preparationSeconds +
        currentStep.durationSeconds +
        cooldownSeconds;

    // Determine the current recording phase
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

    // Calculate the remaining time in the active phase
    const countdownSeconds = isPreparing
        ? preparationSeconds - elapsedSeconds
        : isPerforming
            ? preparationSeconds + currentStep.durationSeconds - elapsedSeconds
            : isCoolingDown
                ? Math.max(0, totalRecordingSeconds - elapsedSeconds)
                : 0;

    // Position in the protocol, expressed as a percentage
    const progress = ((stepIndex + 1) / totalSteps) * 100;

    // Request a recording for the current protocol step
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

    // Stop recording and evaluate the returned quality result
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

            // Track successful steps without adding duplicate identifiers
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

    // Request cancellation and reset the local recording state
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

    // Advance after successful recording and any required rest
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

    // Development helper: skip the current protocol step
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

    // Development helper: return to the previous protocol step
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

    // Request disposal of an unsuccessful recording and reset the step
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

    // Start the configured recovery period
    function handleStartRest() {
        if (recording || loading || quality !== 'OK') return;

        setRestRemaining(currentStep.restSeconds);
        setResting(true);
    }

    // Open the repetitions-in-reserve questionnaire
    function handleShowQuestion() {
        setSelectedAnswer(null);
        setShowQuestion(true);
    }

    // Submit the selected answer through the API service, then rest or advance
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

    // Request session cancellation before returning to Home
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

    // Shared exit confirmation modal used across session views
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

    // Development-only navigation controls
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

    // Questionnaire view shown after applicable recordings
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

                        {/* Selectable repetitions-in-reserve answers */}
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

    // Rest view with circular countdown and upcoming step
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

                        {/* Circular countdown visualization */}
                        <View style={styles.restCircle}>
                            <Svg
                                width={220}
                                height={220}
                                viewBox="0 0 220 220"
                                style={StyleSheet.absoluteFill}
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

                    {/* Development-only rest bypass */}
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

    // Main recording view: instructions, progress, recording and quality feedback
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

                {/* Protocol position indicator */}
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

                {/* Instructions for the current test */}
                <View style={styles.card}>
                    <Text style={styles.cardTitle}>Instructions</Text>

                    <Text style={styles.description}>
                        {currentStep.instruction}
                    </Text>
                </View>

                {/* Configured duration, weight, repetitions and rest */}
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

                {/* Recording timer and phase feedback */}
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


                {/* Successful recording feedback */}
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

                {/* Quality issues returned by the API service */}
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
                {/* Start a new recording */}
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

                {/* Cancel timed recordings or manually stop other recordings */}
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

                {/* Continue to the questionnaire when required */}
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

                {/* Start the required rest period */}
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

                {/* Advance or finish after a successful recording */}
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

                {/* Retry a recording that did not pass the quality check */}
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


// Screen styling
const styles = StyleSheet.create({

    // Main screen layout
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

    // Session header and protocol progress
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

    // Step title and information cards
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

    // Primary action buttons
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

    // Main recording header
    header: {
        flexDirection: 'row',
        justifyContent: 'space-between',
        alignItems: 'center',
        marginTop: 16,
    },

    // Exit confirmation modal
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

    // Recording timer
    timer: {
        fontSize: 48,
        fontWeight: 'bold',
        textAlign: 'center',
        color: '#222222',
        marginVertical: 16,
        fontVariant: ['tabular-nums'],
    },

    // Recording stop and error feedback
    stopButton: {
        backgroundColor: '#C83D3D',
    },
    errorText: {
        color: '#C83D3D',
        marginTop: 12,
    },

    // Signal quality feedback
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

    // Recording phase instruction
    phaseText: {
        fontSize: 24,
        fontWeight: 'bold',
        textAlign: 'center',
        color: '#3659E3',
        marginTop: 12,
    },

    // Rest and questionnaire screen layout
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

    // Rest countdown and recovery instructions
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

    // Upcoming step and disabled action styling
    upNext: {
        fontSize: 12,
        fontWeight: '600',
        color: '#666666',
        marginBottom: 8,
    },
    restDisabledButton: {
        backgroundColor: '#CCCCCC',
    },

    // Repetitions-in-reserve questionnaire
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

    // Development-only controls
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

    // Individual signal quality issue
    qualityIssue: {
        fontSize: 14,
        color: '#B45309',
        marginTop: 6,
    },
});