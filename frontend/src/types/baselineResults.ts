export type BaselineResults = {
    session: string;
    generated_at: string;

    recordings: {
        name: string;
        kind: string;
        duration_s: number;
        side: string | null;
    }[];

    sets: {
        name: string;
        kind: string;
        index: number;
        n_reps: number;
        duration_s: number;
        mean_rep_s: number;
        time_under_tension_s: number;
        rep_duration_change_pct: number;

        fatigue: {
            left: {
                onset_rep: number | null;
                mdf_change_pct: number | null;
                level: string;
            };
            right: {
                onset_rep: number | null;
                mdf_change_pct: number | null;
                level: string;
            };
        };
        asymmetry: {
            mean_si_pct: number | null;
            si_start_pct: number | null;
            si_end_pct: number | null;
        };

        effort_pct_mvc: {
            left: number | null;
            right: number | null;
        };
    }[];

    summary: {
        fatigue: {
            main_set: string;

            mdf_drop_pct: {
                left: number;
                right: number;
            };

            onset_rep: {
                left: number | null;
                right: number | null;
            };

            faster_fatiguing_side: string | null;
        };
        asymmetry: {
            mean_si_pct: number | null;
            level: string;
            harder_working_side: string | null;
        };
    };

    takeaways: string[];

    figures: string[];
};