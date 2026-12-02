export type BaselineStep = {
    id: string;
    title: string;
    instruction: string;
    durationSeconds: number;
    restSeconds: number;
    weightKg?: number;
    reps?: number;
    askQuestion?: boolean;
    autoStop?: boolean;
    preparationSeconds?: number;
    cooldownSeconds?: number;
};

export const baselineProtocol: BaselineStep[] = [

    {
        id: 'rest',
        title: 'Resting muscle activity',
        instruction: 'Sit still with your arms relaxed.',
        durationSeconds: 10,
        restSeconds: 0,
        autoStop: true,
    },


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

    {
        id: 'light_set',
        title: 'Light set',
        instruction: 'Lift with both arms together. Take 2 seconds up and 2 seconds down.',
        durationSeconds: 45,
        restSeconds: 0,
        weightKg: 1,
        reps: 10,
    },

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