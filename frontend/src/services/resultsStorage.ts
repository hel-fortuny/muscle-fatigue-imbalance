let baselineResults: unknown = null;

export function saveBaselineResults(results: unknown) {
    baselineResults = results;
}

export function getBaselineResults() {
    return baselineResults;
}

export function clearBaselineResults() {
    baselineResults = null;
}