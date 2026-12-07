/**
 * Frontend API service
 *
 * Centralizes HTTP communication with the backend and provides simulated
 * operations for the baseline demonstration.
 *
 * DEMO_MODE controls profile creation and the baseline workflow.
 * SIMULATE_SENSORS controls simulated connection and disconnection.
 * Real workout operations and sensor status requests use the backend.
 * Demo analysis retrieves existing results rather than processing new data.
 * The non-demo baseline branches retain the planned API contract and
 * require verification and alignment with the backend before integration.
 */

// Backend address: localhost refers to the device running the frontend.
export const API_URL = process.env.EXPO_PUBLIC_API_URL || 'http://localhost:5000';
// Enable simulated profile and baseline operations.
export const DEMO_MODE = true;
// Use real sensor connections when false.
export const SIMULATE_SENSORS = false;

// Reserved for future backend availability checks.
// Check whether the backend health endpoint reports availability.
export async function checkBackend(): Promise<boolean> {
    const response = await fetch(`${API_URL}/api/health`);

    if (!response.ok) {
        throw new Error('Backend is not available.');
    }

    const data = await response.json();

    return data.ok === true;
}

// Reserved for future retrieval of processed session results.
// Request stored results for a specific backend session.
export async function fetchSessionResults(sessionId: string) {
    const response = await fetch(
        `${API_URL}/api/results/${sessionId}`
    );

    if (!response.ok) {
        throw new Error('Could not retrieve session results.');
    }

    const data = await response.json();

    return data.results;
}

// Retrieve existing demonstration results from the backend.
export async function fetchDemoResults() {
    const response = await fetch(`${API_URL}/api/demo/results`);

    if (!response.ok) {
        throw new Error('Could not retrieve demo results.');
    }

    return await response.json();
}

// ==================================================
// API DATA TYPES
// ==================================================

// User profile data submitted during onboarding.
export type ProfileData = {
    name: string;
    age: number;
    height: number;
    weight: number;
    fitnessLevel: 'Beginner' | 'Intermediate';
};

// Battery status reported by the backend; null indicates unavailable status.
export type BatteryStatus = 'ok' | 'low' | null;

// Individual IMU connection, readiness and optional telemetry.
export type IMUSensor = {
    serial: string;
    position: string | null;
    state: string;
    usable: boolean;
    battery?: number | null;
    battery_status?: BatteryStatus;
    movement?: number | null;
};

// PLUX hub connection and battery information.
export type EMGSensor = {
    connected: boolean;
    state: string;
    message: string;
    battery: number | null;
    battery_status: BatteryStatus;
};

// Shared frontend representation of EMG and IMU connection status.
export type SensorStatus = {
    emg: EMGSensor;
    imuConnected: boolean;
    imuCount: number;
    imuExpected: number;
    imuSensors: IMUSensor[];
};

// Baseline recording result contract (distinct from the real workout response).
export type RecordingResult = {
    quality: {
        ok: boolean;
        issues: string[];
    };
    duration?: number;
    files?: string[];
};

// ==================================================
// SIMULATION HELPER
// ==================================================

function delay(ms: number) {
    return new Promise(resolve => setTimeout(resolve, ms));
}

// ==================================================
// PROFILE CREATION
// ==================================================

// Simulate profile creation; real profile creation is not implemented here.
export async function createProfile(profile: ProfileData) {
    if (DEMO_MODE) {
        await delay(500);

        console.log('Profile created:', profile);

        return {
            user_id: 'U01',
        };
    }

    throw new Error('Backend not connected yet.');
}

// ==================================================
// SENSOR CONNECTION AND STATUS
// ==================================================

// Connect the PLUX hub and IMUs, or return simulated connection data.
export async function connectSensors(): Promise<SensorStatus> {
    if (SIMULATE_SENSORS) {
        await delay(1500);

        return {
            emg: {
                connected: true,
                state: 'connected',
                message: 'PLUX hub connected',
                battery: 95,
                battery_status: 'ok',
            },
            imuConnected: true,
            imuCount: 4,
            imuExpected: 4,
            imuSensors: [
                { serial: 'demo-1', position: 'left-wrist', state: 'connected', usable: true },
                { serial: 'demo-2', position: 'left-arm', state: 'connected', usable: true },
                { serial: 'demo-3', position: 'right-wrist', state: 'connected', usable: true },
                { serial: 'demo-4', position: 'right-arm', state: 'connected', usable: true },
            ],
        };
    }

    // Request real sensor connections, including EMG.
    const response = await fetch(`${API_URL}/api/connect`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            emg: true,
        }),
    }).catch(() => {
        throw new Error(`Could not reach the sensor backend at ${API_URL}. Start backend.py on the recorder computer and check the app's backend address.`);
    });

    const data = await response.json().catch(() => null);

    if (!response.ok) {
        const detail = typeof data?.message === 'string' ? ` ${data.message}` : '';
        throw new Error(`Sensor connection failed (HTTP ${response.status}).${detail}`);
    }

    if (!data?.emg || !Array.isArray(data?.imu?.sensors)) {
        throw new Error(`Unexpected response from ${API_URL}. Check that backend.py is running at that address.`);
    }

    console.log('Sensor connection response:', data);

    return {
        emg: data.emg,
        imuConnected: data.imu.all_connected,
        imuCount: data.imu.count,
        imuExpected: data.imu.expected,
        imuSensors: data.imu.sensors,
    };
}

// Poll real device status and count usable IMUs against expected positions.
export async function getSensorStatus(): Promise<SensorStatus> {
    const response = await fetch(`${API_URL}/api/devices`);

    if (!response.ok) {
        throw new Error('Could not fetch sensor status.');
    }

    const data = await response.json();

    const sensors: IMUSensor[] = data.imus;
    const count = sensors.filter(sensor => sensor.usable).length;
    const expected = data.positions.length;

    return {
        emg: data.emg,
        imuConnected: count === expected && expected > 0,
        imuCount: count,
        imuExpected: expected,
        imuSensors: sensors,
    };
}

// Request backend disconnection; no hardware action in sensor simulation mode.
export async function disconnectSensors(): Promise<void> {
    if (SIMULATE_SENSORS) {
        return;
    }

    const response = await fetch(`${API_URL}/api/disconnect`, {
        method: 'POST',
    });

    if (!response.ok) {
        throw new Error('Could not disconnect sensors.');
    }
}

// Create a real backend session for the workout workflow.
export async function createRealSession(userId: string) {
    const response = await fetch(`${API_URL}/api/session`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            user_id: userId,
            // A workout is one 8-rep set (SET_1), compared with the user's
            // latest baseline. The backend refuses it (409 no_baseline)
            // when the user has no baseline yet.
            session_type: 'workout',
        }),
    });

    const data = await response.json();

    if (!response.ok) {
        throw new Error(
            data.message || 'Could not create session.'
        );
    }

    return data;
}

// Analyse a recorded workout against the user's baseline.
// Runs the processing on the backend (takes a few seconds) and returns
// results.json plus links to the figures (paths relative to API_URL).
export type WorkoutAnalysis = {
    session_id: string;
    results: {
        takeaways: string[];
        summary: { quality: { warnings: string[] } };
        app: {
            baseline_session_id: string | null;
            reps: { left: number; right: number };
            comparison: {
                lifting_speed_change_percent: SideValues;
                range_of_motion_change_percent: SideValues;
                effort_change_percent: SideValues;
            };
        };
    };
    figures: Record<string, string>;
};

type SideValues = { left: number | null; right: number | null };

export async function analyseWorkout(
    sessionId: string
): Promise<WorkoutAnalysis> {
    const response = await fetch(`${API_URL}/api/analyse`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            session_id: sessionId,
        }),
    });

    const data = await response.json();

    if (!response.ok) {
        throw new Error(
            data.message || 'Could not analyse the workout.'
        );
    }

    return data;
}

// ==================================================
// BASELINE SESSION CREATION
// ==================================================

// Create a baseline session; the demo generates a local session identifier.
export async function createSession(userId: string) {
    if (DEMO_MODE) {
        await delay(500);

        const sessionId = `${userId}_${Date.now()}`;

        console.log('Session created:', sessionId);

        return {
            session_id: sessionId,
        };
    }

    const response = await fetch(`${API_URL}/api/sessions`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            user_id: userId,
            type: 'baseline',
        }),
    });

    if (!response.ok) {
        throw new Error('Could not create session.');
    }

    return await response.json();
}

// ==================================================
// RECORDING STATE AND START OPERATIONS
// ==================================================

// Module-level state for a single simulated baseline recording.
let activeStep: string | null = null;
let recordingStartTime = 0;
let activeRecordingId: string | null = null;

// Start real acquisition with EMG and all required IMUs.
export async function startRealRecording(
    sessionId: string,
    step: string,
    weightKg?: number
) {
    const response = await fetch(`${API_URL}/api/record/start`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            session_id: sessionId,
            step: step,
            emg: true,
            require_all: true,
            dumbbell_kg: weightKg,
        }),
    });

    const data = await response.json();

    if (!response.ok) {
        throw new Error(
            data.message || 'Could not start recording.'
        );
    }

    return data;
}

// Retrieve backend recording state, elapsed time and error information.
export async function getRecordingStatus() {
    const response = await fetch(`${API_URL}/api/status`);

    const data = await response.json();

    if (!response.ok) {
        throw new Error(
            data.message || 'Could not fetch recording status.'
        );
    }

    return data;
}

// Start a simulated baseline recording or use the planned baseline endpoint.
export async function startRecording(
    sessionId: string,
    stepId: string,
    weightKg?: number
) {
    if (DEMO_MODE) {
        await delay(500);

        activeStep = stepId;
        recordingStartTime = Date.now();
        activeRecordingId = `${stepId}_${Date.now()}`;

        console.log('Recording started:', {
            sessionId,
            stepId,
            weightKg,
            recordingId: activeRecordingId,
        });

        return {
            recording_id: activeRecordingId,
            success: true,
            start_time: recordingStartTime,
        };
    }

    const response = await fetch(
        `${API_URL}/api/sessions/${sessionId}/recordings/start`,
        {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                step: stepId,
                weight_kg: weightKg,
            }),
        }
    );

    if (!response.ok) {
        throw new Error('Could not start recording.');
    }

    return await response.json();
}

// Stop real acquisition and retrieve the backend recording and quality result.
export async function stopRealRecording() {
    const response = await fetch(`${API_URL}/api/record/stop`, {
        method: 'POST',
    });

    const data = await response.json();

    if (!response.ok) {
        throw new Error(
            data.message || 'Could not stop recording.'
        );
    }

    return data;
}

// ==================================================
// BASELINE RECORDING STOP
// ==================================================

// Stop a baseline recording; demo quality and file names are simulated.
export async function stopRecording(
    sessionId: string
): Promise<RecordingResult> {

    if (DEMO_MODE) {
        if (activeStep === null) {
            throw new Error('No active recording.');
        }

        const duration =
            (Date.now() - recordingStartTime) / 1000;

        await delay(500);

        // Placeholder file names only; no CSV files are created by this branch.
        const files = [
            `${activeStep}_emg.csv`,
            `${activeStep}_imu.csv`,
        ];

        activeStep = null;
        activeRecordingId = null;

        return {
            quality: {
                ok: true,
                issues: [],
            },
            duration: duration,
            files: files,
        };
    }

    const response = await fetch(
        `${API_URL}/api/sessions/${sessionId}/recordings/stop`,
        {
            method: 'POST',
        }
    );

    if (!response.ok) {
        throw new Error('Could not stop recording.');
    }

    return await response.json();
}

// ==================================================
// BASELINE RECORDING DISCARD
// ==================================================

// Request discard of a baseline recording; demo mode only logs the action.
export async function discardRecording(
    sessionId: string,
    recordingId: string
): Promise<void> {

    if (DEMO_MODE) {
        await delay(500);

        console.log('Recording discarded:', {
            sessionId,
            recordingId,
        });

        return;
    }

    const response = await fetch(
        `${API_URL}/api/sessions/${sessionId}/recordings/${recordingId}/discard`,
        {
            method: 'POST',
        }
    );

    if (!response.ok) {
        throw new Error('Could not discard recording.');
    }
}
// ==================================================
// BASELINE RECORDING CANCELLATION
// ==================================================

// Cancel a baseline recording; demo mode resets local recording state.
export async function cancelRecording(
    sessionId: string
): Promise<void> {

    if (DEMO_MODE) {
        await delay(500);

        console.log('Recording cancelled:', {
            sessionId,
            recordingId: activeRecordingId,
        });

        activeStep = null;
        activeRecordingId = null;
        recordingStartTime = 0;

        return;
    }

    const response = await fetch(
        `${API_URL}/api/sessions/${sessionId}/recordings/cancel`,
        {
            method: 'POST',
        }
    );

    if (!response.ok) {
        throw new Error('Could not cancel recording.');
    }
}

// ==================================================
// BASELINE SESSION CANCELLATION
// ==================================================

// Cancel a baseline session; demo mode resets local recording state.
export async function cancelSession(
    sessionId: string
): Promise<void> {

    if (DEMO_MODE) {
        await delay(500);

        console.log('Session cancelled:', sessionId);

        activeStep = null;
        activeRecordingId = null;
        recordingStartTime = 0;

        return;
    }

    const response = await fetch(
        `${API_URL}/api/sessions/${sessionId}/cancel`,
        {
            method: 'POST',
        }
    );

    if (!response.ok) {
        throw new Error('Could not cancel session.');
    }
}
// ==================================================
// SUBJECTIVE FATIGUE ANSWERS (RIR)
// ==================================================

// Submit repetitions in reserve (RIR); demo mode logs rather than persists answers.
export async function saveRecordingAnswer(
    sessionId: string,
    recordingId: string,
    repsRemaining: number
): Promise<void> {

    if (DEMO_MODE) {
        await delay(500);

        console.log('Recording answer saved:', {
            sessionId,
            recordingId,
            repsRemaining,
        });

        return;
    }

    const response = await fetch(
        `${API_URL}/api/sessions/${sessionId}/recordings/${recordingId}`,
        {
            method: 'PATCH',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                reps_remaining: repsRemaining,
            }),
        }
    );

    if (!response.ok) {
        throw new Error('Could not save recording answer.');
    }
}
// ==================================================
// BASELINE ANALYSIS START
// ==================================================

// Module-level state for simulated baseline analysis progress.
let analysisStartTime = 0;
let analysingSessionId: string | null = null;

// Initiate baseline analysis; demo mode starts a local progress timer.
export async function completeSession(
    sessionId: string
): Promise<void> {

    if (DEMO_MODE) {
        await delay(500);

        analysisStartTime = Date.now();
        analysingSessionId = sessionId;

        console.log('Baseline analysis started:', sessionId);

        return;
    }

    const response = await fetch(
        `${API_URL}/api/sessions/${sessionId}/complete`,
        {
            method: 'POST',
        }
    );

    if (!response.ok) {
        throw new Error('Could not complete session.');
    }
}

// ==================================================
// BASELINE ANALYSIS POLLING
// ==================================================

// Analysis polling response: processing or completed with results.
export type AnalysisResponse =
    | { status: 'processing' }
    | { status: 'done'; results: unknown };

// Poll baseline analysis; demo mode returns existing results after a delay.
export async function getResults(
    sessionId: string
): Promise<AnalysisResponse> {
    if (DEMO_MODE) {
        await delay(300);

        if (analysingSessionId !== sessionId) {
            throw new Error('Analysis has not started.');
        }

        const elapsed = Date.now() - analysisStartTime;

        if (elapsed < 5000) {
            return { status: 'processing' };
        }

        // Retrieve existing demo data, not results from the simulated recording.
        const results = await fetchDemoResults();

        return {
            status: 'done',
            results: results,
        };
    }

    const response = await fetch(
        `${API_URL}/api/sessions/${sessionId}/results`
    );

    if (response.status === 202) {
        return { status: 'processing' };
    }

    if (response.status !== 200) {
        throw new Error('Could not retrieve results.');
    }

    return {
        status: 'done',
        results: await response.json(),
    };
}
