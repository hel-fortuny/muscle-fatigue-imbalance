/**
 * Intermediate progress screen
 *
 * Provides detailed workout history, performance
 * statistics and comparisons over time.
 */

import { StyleSheet, Text } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

export default function IntermediateProgress() {
  return (
    <SafeAreaView style={styles.container}>
      <Text style={styles.title}>Progress – Intermediate</Text>

      <Text style={styles.subtitle}>
        Track your muscle performance over time.
      </Text>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    padding: 24,
    backgroundColor: '#ffffff',
  },
  title: {
    fontSize: 28,
    fontWeight: '700',
    marginBottom: 8,
  },
  subtitle: {
    fontSize: 16,
    color: '#64748b',
  },
});