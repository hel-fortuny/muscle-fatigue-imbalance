const API_URL = 'http://localhost:5000';
export const DEMO_MODE = true;
export const SIMULATE_SENSORS = false;

export async function checkBackend(): Promise<boolean> {
    const response = await fetch(`${API_URL}/api/health`);

    if (!response.ok) {
        throw new Error('Backend is not available.');
    }

    const data = await response.json();

    return data.ok === true;
}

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

export async function fetchDemoResults() {
    const response = await fetch(`${API_URL}/api/demo/results`);

    if (!response.ok) {
        throw new Error('Could not retrieve demo results.');
    }

    return await response.json();
}

// Types

export type ProfileData = {
    name: string;
    age: number;
    height: number;
    weight: number;
    fitnessLevel: 'Beginner' | 'Intermediate';
};

export type BatteryStatus = 'ok' | 'low' | null;

export type IMUSensor = {
    serial: string;
    position: string | null;
    state: string;
    usable: boolean;
    battery?: number | null;
    battery_status?: BatteryStatus;
    movement?: number | null;
};

export type EMGSensor = {
    connected: boolean;
    state: string;
    message: string;
    battery: number | null;
    battery_status: BatteryStatus;
};

export type SensorStatus = {
    emg: EMGSensor;
    imuConnected: boolean;
    imuCount: number;
    imuExpected: number;
    imuSensors: IMUSensor[];
};

export type RecordingResult = {
    quality: {
        ok: boolean;
        issues: string[];
    };
    duration?: number;
    files?: string[];
};

// Simulated delay

function delay(ms: number) {
    return new Promise(resolve => setTimeout(resolve, ms));
}

// Create user profile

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

// Connect sensors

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

    const response = await fetch(`${API_URL}/api/connect`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            emg: true,
        }),
    });

    if (!response.ok) {
        throw new Error('Could not connect sensors.');
    }

    const data = await response.json();

    console.log('Sensor connection response:', data);

    return {
        emg: data.emg,
        imuConnected: data.imu.all_connected,
        imuCount: data.imu.count,
        imuExpected: data.imu.expected,
        imuSensors: data.imu.sensors,
    };
}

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

export async function createRealSession(userId: string) {
    const response = await fetch(`${API_URL}/api/session`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            user_id: userId,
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

// Create session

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

// Start recording

let activeStep: string | null = null;
let recordingStartTime = 0;
let activeRecordingId: string | null = null;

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

// Stop recording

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

// Discard recording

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
// Cancel recording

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

// Cancel session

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
// Save repetitions remaining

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
// Complete baseline session

let analysisStartTime = 0;
let analysingSessionId: string | null = null;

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

// Get analysis results

export type AnalysisResponse =
    | { status: 'processing' }
    | { status: 'done'; results: unknown };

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