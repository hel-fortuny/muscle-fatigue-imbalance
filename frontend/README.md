# Muscle App – Frontend

> **Development status:** This application is currently
> under active development. This README describes the
> current prototype implementation and will be updated
> as new features and backend integrations are completed.

## Project Overview

Muscle App is a training application designed to provide
feedback on muscle fatigue, muscle imbalance and exercise
performance using electromyography (EMG) and inertial
measurement unit (IMU) data.

The application guides users through a baseline assessment
and subsequent workout sessions. The long-term objective is
to provide personalized training feedback based on
individual muscle activation and movement patterns.

The frontend is responsible for:

- User onboarding and profile management.
- Sensor connection and status visualization.
- Guidance through the baseline assessment.
- Starting and stopping workout recordings.
- Recording quality feedback.
- Visualization of muscle fatigue, muscle asymmetry and
  exercise performance.

The frontend is currently a functional prototype combining
real sensor integration with simulated baseline functionality.

## Technology Stack

| Technology | Purpose |
|------------|---------|
| React Native | Cross-platform user interface |
| Expo | Application development environment |
| Expo Router | File-based navigation |
| TypeScript | Type-safe application development |
| AsyncStorage | Persistent local user profile storage |
| React Native SVG | Graphical visualizations |
| Ionicons | Interface icons |
| HTTP / JSON | Communication with the Python backend |

## Getting Started

### Prerequisites

- Node.js and npm
- Python backend environment
- Installed backend dependencies
- Expo Go for physical mobile device testing (optional)
- PLUX EMG hub and Movesense IMU sensors for real recordings

The frontend has primarily been developed and tested using
the Expo web development environment.

### 1. Install frontend dependencies

From the repository root:

```bash
cd frontend
npm install
```

For local web development, run `python start_app.py` from the repository
root with the Python environment activated. It starts the backend and Expo
with an automatically assigned backend port on macOS and Windows. The
steps below describe manual startup.

### 2. Start the backend

Open a separate terminal in the repository root.

Ensure that the required Python dependencies are installed
and that the appropriate Python environment is active.

If you are using a virtual environment, activate it first.

Start the backend:

```bash
python backend.py
```

Refer to the backend documentation for Python dependencies,
sensor configuration and platform-specific requirements.

By default, the frontend expects the backend to be available at:

```text
http://localhost:5000
```

### 3. Start the frontend

In a separate terminal:

```bash
cd frontend
npx expo start
```

Press `w` in the Expo terminal to open the application
in a web browser.

Other available development options include Expo Go,
an Android emulator or an iOS simulator.

If the application encounters bundling or caching issues,
restart Expo using:

```bash
npx expo start --clear
```

### 4. TypeScript validation

To check the frontend for TypeScript errors:

```bash
npx tsc --noEmit
```

Run this command from the frontend directory.

## Frontend Architecture

The frontend is separated into screens, reusable components,
configuration files, service functions and data types.

The screens are responsible for user interaction and navigation,
while the service layer manages backend communication and
local data storage.

```text
User Interface
      |
      v
Screens and Components
      |
      v
Service Layer
      |
      +--------------------+
      |                    |
      v                    v
Local Storage         Python Backend
                           |
                           v
                    EMG / IMU Sensors
                           |
                           v
                    Signal Processing
```

Sensor acquisition and signal processing are handled outside
the frontend. The frontend sends recording commands and
receives status information and analysis results through
HTTP requests.

## Folder Structure

```text
frontend/
├── assets/
├── src/
│   ├── app/
│   │   ├── (onboarding)/
│   │   │   ├── _layout.tsx
│   │   │   ├── welcome.tsx
│   │   │   ├── register.tsx
│   │   │   └── personal-info.tsx
│   │   │
│   │   ├── (tabs)/
│   │   │   ├── _layout.tsx
│   │   │   ├── index.tsx
│   │   │   ├── workout.tsx
│   │   │   ├── progress.tsx
│   │   │   └── profile.tsx
│   │   │
│   │   ├── (baseline)/
│   │   │   ├── _layout.tsx
│   │   │   ├── baseline-intro.tsx
│   │   │   ├── baseline-session.tsx
│   │   │   ├── baseline-complete.tsx
│   │   │   ├── baseline-analysis.tsx
│   │   │   └── baseline-results.tsx
│   │   │
│   │   ├── (workout)/
│   │   │   ├── _layout.tsx
│   │   │   └── workout-session.tsx
│   │   │
│   │   ├── connect-sensors.tsx
│   │   └── _layout.tsx
│   │
│   ├── components/
│   │   ├── baseline/
│   │   │   ├── FatigueAnalysis.tsx
│   │   │   ├── MuscleImbalance.tsx
│   │   │   ├── SetPerformance.tsx
│   │   │   ├── SetSelector.tsx
│   │   │   └── resultsStyles.ts
│   │   ├── ExpandableSection.tsx
│   │   └── app-tabs.tsx
│   │
│   ├── constants/
│   │   └── baselineProtocol.ts
│   │
│   ├── services/
│   │   ├── api.ts
│   │   ├── resultsStorage.ts
│   │   └── userStorage.ts
│   │
│   └── types/
│       └── baselineResults.ts
│
├── app.json
├── package.json
├── package-lock.json
├── tsconfig.json
└── README.md
```

### Directory Responsibilities

| Directory | Responsibility |
|-----------|----------------|
| `app/` | Application screens and navigation |
| `components/` | Reusable user interface components |
| `constants/` | Baseline protocol configuration |
| `services/` | Backend communication and data storage |
| `types/` | Shared TypeScript data structures |
| `assets/` | Application icons and graphical resources |

## Application Workflow

### User Onboarding

The user creates a local profile by entering personal
information and training experience.

The profile is stored using AsyncStorage and restored
when the application is reopened.

The registration interface is currently a prototype.
Server-side authentication and account management have
not yet been implemented.

### Baseline Assessment

The baseline assessment is intended to establish an
individual reference for muscle activation, fatigue
and asymmetry.

The current frontend workflow is:

```text
Home
  |
  v
Baseline Introduction
  |
  v
Sensor Connection
  |
  v
Baseline Session
  |
  v
Baseline Completion
  |
  v
Baseline Analysis
  |
  v
Baseline Results
  |
  v
Home
```

The baseline protocol is defined in:

```text
src/constants/baselineProtocol.ts
```

The configuration controls:

- Exercise sequence.
- Exercise instructions.
- Recording duration.
- Rest periods.
- Dumbbell weight.
- Target repetition count.
- Automatic or manual recording termination.
- Preparation and cooldown periods.
- Subjective fatigue questions.

The subjective fatigue questions use the concept of
Repetitions in Reserve (RIR), where the user estimates
how many additional repetitions could have been performed
before reaching muscular failure.

The current frontend baseline protocol is intended for
demonstration purposes and must be synchronized with the
final backend recording protocol before full integration.

### Baseline Results

The baseline results screen presents three main
analysis categories.

#### Fatigue Analysis

Displays:

- Repetition counts across failure sets.
- Changes in repetition count between failure sets.
- Estimated fatigue onset for the left and right arms.

#### Muscle Imbalance

Displays:

- Overall muscle asymmetry.
- Relative muscle activation for each arm.
- Muscle activation normalized to MVC.
- Changes in asymmetry during individual sets.

Relative muscle activation should not be interpreted
directly as muscle force or strength.

#### Set Performance

Displays:

- Number of repetitions.
- Mean repetition duration.
- Time under tension.
- Changes in repetition duration.
- Comparison of performance across exercise sets.

The analysis components visualize metrics calculated
by the signal processing pipeline. They do not perform
the underlying EMG or IMU signal processing.

### Workout Session

The workout functionality currently supports a single
bilateral bicep curl set with self-paced repetitions.

The current workflow is:

```text
Workout
  |
  v
Sensor Connection
  |
  v
Enter Dumbbell Weight
  |
  v
Start Recording
  |
  v
Wait for Sensors to Become Ready
  |
  v
Perform Exercise
  |
  v
Stop Recording
  |
  v
Recording Quality Feedback
```

Unlike the current baseline demonstration, workout
recordings are connected to the real backend.

The workout screen supports:

- User-defined dumbbell weight.
- Real EMG and IMU recordings.
- Recording preparation status.
- Recording duration obtained from the backend.
- Manual recording termination.
- Recording quality feedback.
- Retry functionality.
- Sensor reconnection when required.
- Feedback when a recorder restart is required.

Workout-specific analysis results and long-term workout
history are not yet implemented in the frontend.

## Sensor Integration

The application is designed to work with:

- One PLUX EMG hub.
- Four Movesense IMU sensors.

The expected IMU positions are:

- Left wrist.
- Left upper arm.
- Right wrist.
- Right upper arm.

The shared sensor connection screen is located in:

```text
src/app/connect-sensors.tsx
```

This screen is used by both the baseline and workout flows.

It displays sensor connection status, IMU positions and
available battery information. The application requires
the expected sensors to be connected before allowing the
user to continue from this screen.

The frontend communicates with the backend rather than
connecting directly to the sensors.

## Backend Communication

All frontend API functions are collected in:

```text
src/services/api.ts
```

This service layer separates HTTP communication from
the user interface.

The following endpoints are used or exposed through
the current backend integration functions:

| Method | Endpoint | Purpose |
|--------|----------|---------|
| GET | `/api/health` | Backend availability |
| POST | `/api/connect` | Connect sensors |
| GET | `/api/devices` | Retrieve sensor status |
| POST | `/api/disconnect` | Disconnect sensors |
| POST | `/api/session` | Create recording session |
| POST | `/api/record/start` | Start recording |
| GET | `/api/status` | Retrieve recording status |
| POST | `/api/record/stop` | Stop recording and retrieve quality feedback |
| GET | `/api/demo/results` | Retrieve existing demo analysis results |
| GET | `/api/results/{sessionId}` | Retrieve session results |

Some API functions are retained for future integration
and are not currently called by the application screens.

The file also contains planned baseline API endpoints
that have not yet been aligned with the current backend.

## Demo Mode and Sensor Configuration

The following configuration is located at the top of
`src/services/api.ts`:

```typescript
const API_URL = process.env.EXPO_PUBLIC_API_URL || 'http://localhost:5000';

export const DEMO_MODE = true;
export const SIMULATE_SENSORS = false;
```

### DEMO_MODE

When enabled, selected baseline and profile operations
are simulated.

This includes:

- User profile creation.
- Baseline session creation.
- Baseline recording start and stop.
- Baseline recording quality responses.
- Recording cancellation and discard operations.
- Submission of subjective fatigue answers.
- Baseline analysis processing delay.

The final baseline results are retrieved from an existing
analysis result through the backend demo endpoint.

The displayed baseline results are therefore not calculated
from recordings performed during the simulated session.

Setting `DEMO_MODE` to `false` does not currently enable
a fully integrated baseline assessment. The remaining
baseline endpoints and recording protocol must first be
aligned with the backend.

### SIMULATE_SENSORS

When enabled, the sensor connection function returns
simulated sensor information instead of connecting
to physical sensors.

When disabled, sensor connection and disconnection
requests are sent to the real backend.

This setting does not simulate all sensor status requests
or real workout recording operations. It should not be
considered a complete hardware-free simulation mode.

### Current Configuration

| Functionality | Current Implementation |
|---------------|------------------------|
| User registration | Simulated |
| Local profile storage | Functional |
| Sensor connection | Real |
| Sensor status | Real |
| Baseline recording | Simulated |
| Baseline recording quality | Simulated |
| Baseline analysis | Existing demo results |
| Baseline result visualization | Functional |
| Workout recording | Real |
| Workout recording quality | Real |
| Workout analysis | Not implemented |
| Workout history | Not implemented |

## Data Storage

### User Profile Storage

The user profile is stored locally using AsyncStorage.

```text
src/services/userStorage.ts
```

The stored information includes:

- User identifier.
- Name and email address.
- Age, height and weight.
- Training experience.
- Onboarding completion status.
- Baseline completion status.
- Latest baseline session identifier.
- Baseline completion timestamp.

This information persists between application restarts.

The current storage solution supports one local user
profile and is not synchronized with a backend database.

### Baseline Results Storage

Baseline analysis results are temporarily stored in memory.

```text
src/services/resultsStorage.ts
```

This allows the analysis screen to transfer results to
the results screen without passing a large JSON object
through navigation parameters.

The results are lost when the application is restarted
or the web page is reloaded.

Persistent storage of analysis results and workout history
remains future work.

### Analysis Result Structure

The expected baseline analysis result structure is defined in:

```text
src/types/baselineResults.ts
```

This type describes the JSON structure expected by the
baseline results screen and its analysis components.

Any changes to the backend analysis output may require
corresponding updates to this type and the visualization
components.

## Navigation

The application uses Expo Router and file-based routing.

The main navigation groups are:

- `(onboarding)` – registration and personal information.
- `(tabs)` – main application navigation.
- `(baseline)` – baseline assessment workflow.
- `(workout)` – workout recording workflow.

The main tab navigation contains:

- Home.
- Workout.
- Progress.
- Profile.

The Progress screen is currently a placeholder for
future workout history and long-term performance tracking.

## Development and Debugging

Development-only controls are available in parts of
the baseline workflow.

These controls facilitate testing without completing
the entire physical baseline assessment.

Examples include skipping exercise steps, rest periods
and proceeding to the analysis screen.

These controls are intended for development and
demonstration purposes and should not be used as part
of a real baseline assessment.

## Mobile Device Testing

The current backend URL uses localhost:

```typescript
const API_URL = process.env.EXPO_PUBLIC_API_URL || 'http://localhost:5000';
```

This works when the frontend is running in a web browser
on the same computer as the backend.

When testing on a physical mobile device, localhost refers
to the mobile device itself rather than the computer
running the backend.

For mobile testing:

1. Connect the mobile device and backend computer to
   the same accessible network.
2. Start the backend with `RECORDER_HOST=0.0.0.0 python backend.py` on macOS.
3. Set `EXPO_PUBLIC_API_URL` in `frontend/.env.local` using the backend
   computer's local network IP address, then restart Expo.
4. Ensure that the required backend port is accessible.

For example:

```dotenv
EXPO_PUBLIC_API_URL=http://192.168.1.100:5000
```

The IP address above is only an example and must be
replaced with the actual address of the backend computer.

## Known Limitations

The application is currently a development prototype.

- Full baseline recording and analysis integration
  has not yet been completed.
- The frontend baseline protocol must be aligned with
  the final backend protocol.
- Baseline demo results are based on existing analysis
  data rather than the current user's recordings.
- Some baseline exercise weights and rest periods
  are hardcoded.
- Real authentication and server-side user management
  are not implemented.
- Local user profile storage is not encrypted.
- Analysis results are stored temporarily in memory.
- Workout analysis and workout history are not implemented.
- Sensor simulation is incomplete.
- Backend response structures are not fully validated
  at runtime.
- API requests do not have explicit request timeouts.
- Physical sensor reliability depends on the backend,
  sensor hardware and recording environment.
- Full mobile device integration requires additional testing.

The application is intended for research and development
and is not a clinically validated assessment tool.

## Future Development

Planned or proposed improvements include:

- Complete integration of the baseline recording workflow.
- Synchronization of the frontend and backend protocols.
- Integration of real baseline analysis results.
- Personalized baseline exercise parameters.
- Workout-specific fatigue and asymmetry analysis.
- Comparison of workout results with individual
  baseline measurements.
- Multiple exercise sets within a workout session.
- Persistent workout history.
- Long-term performance and progress visualization.
- Improved recording error handling and recovery.
- User authentication and backend profile management.
- Gamification and personalized training feedback.
- Improved mobile device support.

## Development Resources

- [Expo Documentation](https://docs.expo.dev/)
- [Expo Router](https://docs.expo.dev/router/introduction/)
- [React Native](https://reactnative.dev/)
- [TypeScript](https://www.typescriptlang.org/)
- [AsyncStorage](https://react-native-async-storage.github.io/async-storage/)
