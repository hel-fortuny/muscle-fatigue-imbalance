/**
 * Baseline session protocol
 *
 * Defines the sequence of exercises and recordings performed
 * during a baseline session.
 *
 * Each step specifies the exercise instructions, recording
 * duration, rest period and optional exercise parameters.
 *
 * The baseline session screen uses this configuration to
 * manage the exercise sequence, recording timers, rest periods
 * and subjective fatigue questions.
 *
 * The current protocol is used for the frontend demonstration
 * and must be aligned with the final backend recording protocol
 * before full integration.
 */

// Configuration for an individual baseline step
export type BaselineStep = {
    // Unique identifier for the recording step
    id: string;

    // Exercise title and instructions displayed to the user
    title: string;
    instruction: string;

    // Planned exercise duration and subsequent rest period
    durationSeconds: number;
    restSeconds: number;

    // Optional exercise weight per dumbbell and target repetitions
    weightKg?: number;
    reps?: number;

    // Whether to display a subjective fatigue question after recording
    askQuestion?: boolean;

    // Whether recording should stop automatically
    autoStop?: boolean;

    // Optional recording periods before and after the contraction
    preparationSeconds?: number;
    cooldownSeconds?: number;
};

// Ordered sequence of baseline recording steps
export const baselineProtocol: BaselineStep[] = [

    // ==================================================
    // RESTING MUSCLE ACTIVITY
    // ==================================================

    // Record resting muscle activity while the user is relaxed
    {
        id: 'rest',
        title: 'Resting muscle activity',
        instruction: 'Sit still with your arms relaxed.',
        durationSeconds: 10,
        restSeconds: 0,
        autoStop: true,
    },

    // ==================================================
    // MAXIMUM VOLUNTARY CONTRACTION (MVC) – RIGHT ARM
    // ==================================================

    // Generate three MVC recordings for the right arm.
    // Each recording includes preparation, contraction and cooldown.
    // MVC measurements provide a reference for muscle activation
    // normalization in the subsequent analysis.
    ...[1, 2, 3].map((n) => ({
        id: `mvc_right_${n}`,
        title: `MVC – Right arm (${n}/3)`,
        instruction: 'Keep your elbow at 90°, palm up, and pull up as hard as you can.',
        durationSeconds: 5,
        restSeconds: 5,
        autoStop: true,
        preparationSeconds: 3,
        cooldownSeconds: 2,
    })),

    // ==================================================
    // MAXIMUM VOLUNTARY CONTRACTION (MVC) – LEFT ARM
    // ==================================================

    // Generate three corresponding MVC recordings for the left arm
    ...[1, 2, 3].map((n) => ({
        id: `mvc_left_${n}`,
        title: `MVC – Left arm (${n}/3)`,
        instruction: 'Keep your elbow at 90°, palm up, and pull up as hard as you can.',
        durationSeconds: 5,
        restSeconds: 5,
        autoStop: true,
        preparationSeconds: 3,
        cooldownSeconds: 2,
    })),

    // ==================================================
    // LIGHT EXERCISE SET
    // ==================================================

    // Low-load bilateral exercise with a predefined repetition
    // target and controlled movement tempo.
    // Recording is stopped manually by the user.
    {
        id: 'light_set',
        title: 'Light set',
        instruction: 'Lift with both arms together. Take 2 seconds up and 2 seconds down.',
        durationSeconds: 45,
        restSeconds: 0,
        weightKg: 1,
        reps: 10,
    },

    // ==================================================
    // FIXED REPETITION SETS
    // ==================================================

    // Generate three sets with a predefined repetition count
    // and dumbbell weight.
    //
    // Each set is followed by a subjective fatigue question
    // and a configured rest period.
    ...[1, 2, 3].map((n) => ({
        id: `fixed_set_${n}`,
        title: `Fixed set (${n}/3)`,
        instruction: 'Perform 4 repetitions with both arms together.',
        durationSeconds: 20,
        restSeconds: 150,
        weightKg: 4,
        reps: 4,
        askQuestion: true,
    })),

    // ==================================================
    // SETS TO MUSCULAR FAILURE
    // ==================================================

    // Generate three sets performed until muscular failure.
    // Unlike fixed sets, these sets have no predefined
    // repetition target and are stopped manually.
    //
    // The user verbally indicates when they estimate that
    // two repetitions remain before failure.
    //
    // A subjective fatigue question is displayed after each set.
    ...[1, 2, 3].map((n) => ({
        id: `failure_set_${n}`,
        title: `Failure set (${n}/3)`,
        instruction: 'Lift with both arms until you cannot complete another repetition. Say "two left" when you think you have two repetitions left.',
        durationSeconds: 60,
        restSeconds: 0,
        weightKg: 4,
        askQuestion: true,
    })),
];