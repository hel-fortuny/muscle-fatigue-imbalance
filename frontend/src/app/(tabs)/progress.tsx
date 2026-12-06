/**
 * Progress screen
 *
 * Placeholder for the future training progress feature.
 * Intended to display workout history, previous analysis results
 * and changes in muscle performance over time.
 *
 * Progress tracking is not yet implemented.
 */

import { StyleSheet, Text } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

export default function ProgressScreen() {
  return (
    <SafeAreaView style={styles.container}>

      {/* Placeholder for future progress content */}
      <Text>Progress</Text>

    </SafeAreaView>
  );
}

// Screen styling
const styles = StyleSheet.create({

  // Main screen layout
  container: {
    flex: 1,
    padding: 24,
  },
});