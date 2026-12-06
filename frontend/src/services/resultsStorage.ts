/**
 * Temporary baseline results storage
 *
 * Stores baseline analysis results in memory so that they
 * can be shared between the analysis and results screens.
 *
 * Results are not stored persistently and will be lost
 * when the application is restarted or the page is reloaded.
 *
 * Persistent storage of session results and workout history
 * is planned for future development.
 */

// In-memory storage for the latest baseline analysis results
let baselineResults: unknown = null;

// Store the analysis results for subsequent visualization
export function saveBaselineResults(results: unknown) {
    baselineResults = results;
}

// Retrieve the currently stored baseline results
export function getBaselineResults() {
    return baselineResults;
}

// Remove the stored baseline results from memory
export function clearBaselineResults() {
    baselineResults = null;
}