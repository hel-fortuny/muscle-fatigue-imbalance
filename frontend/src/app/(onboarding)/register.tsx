/**
 * Registration screen
 *
 * First step of the onboarding process. Collects the user's
 * name, email address and password, and performs basic form
 * validation before navigating to the personal information screen.
 *
 * Authentication is not yet implemented. Passwords are only
 * validated locally and are not stored or sent to the backend.
 */

import { useRouter } from 'expo-router';
import { useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, TextInput } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

export default function RegisterScreen() {
  const router = useRouter();

  // Registration form state
  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');

  // Form validation feedback
  const [error, setError] = useState('');

  // Validate the form before proceeding to the next onboarding step
  function handleContinue() {

    // Check that all required fields have been completed
    if (!firstName.trim() || !lastName.trim() || !email.trim() || !password || !confirmPassword) {
      setError('Please fill in all fields.');
      return;
    }

    // Ensure that the entered passwords match
    if (password !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }

    // Clear previous validation errors
    setError('');

    // Pass basic user information to the next screen.
    // Passwords are intentionally excluded from navigation parameters.
    router.push({
      pathname: '/personal-info',
      params: {
        firstName,
        lastName,
        email,
      },
    });
  }

  return (
    <SafeAreaView style={styles.container}>
      <ScrollView contentContainerStyle={styles.content}>

        {/* Back navigation */}
        <Pressable onPress={() => router.back()}>
          <Text style={styles.back}>← Back</Text>
        </Pressable>

        {/* Registration header and step indicator */}
        <Text style={styles.step}>Step 1 of 2</Text>
        <Text style={styles.title}>Create account</Text>
        <Text style={styles.subtitle}>Let's get started.</Text>

        {/* User identity fields */}
        <Text style={styles.label}>First name</Text>
        <TextInput
          style={styles.input}
          value={firstName}
          onChangeText={setFirstName}
          placeholder="First name"
        />

        <Text style={styles.label}>Last name</Text>
        <TextInput
          style={styles.input}
          value={lastName}
          onChangeText={setLastName}
          placeholder="Last name"
        />

        <Text style={styles.label}>Email</Text>
        <TextInput
          style={styles.input}
          value={email}
          onChangeText={setEmail}
          keyboardType="email-address"
          autoCapitalize="none"
          placeholder="Email"
        />

        {/* Password fields with hidden text input */}
        <Text style={styles.label}>Password</Text>
        <TextInput
          style={styles.input}
          value={password}
          onChangeText={setPassword}
          secureTextEntry
          placeholder="Password"
        />

        <Text style={styles.label}>Confirm password</Text>
        <TextInput
          style={styles.input}
          value={confirmPassword}
          onChangeText={setConfirmPassword}
          secureTextEntry
          placeholder="Confirm password"
        />

        {/* Display validation errors when present */}
        {error !== '' && (
          <Text style={styles.error}>{error}</Text>
        )}

        {/* Continue to the personal information screen */}
        <Pressable style={styles.button} onPress={handleContinue}>
          <Text style={styles.buttonText}>Continue</Text>
        </Pressable>

      </ScrollView>
    </SafeAreaView>
  );
}

// Screen styling
const styles = StyleSheet.create({

  // Main layout and responsive content width
  container: {
    flex: 1,
    backgroundColor: '#F5F5F5',
  },
  content: {
    padding: 24,
    width: '100%',
    maxWidth: 450,
    alignSelf: 'center',
  },

  // Back navigation
  back: {
    color: '#3659E3',
    fontSize: 16,
    marginBottom: 24,
  },

  // Registration header and step indicator
  step: {
    color: '#3659E3',
    fontSize: 14,
    marginBottom: 8,
  },
  title: {
    fontSize: 32,
    fontWeight: 'bold',
    color: '#222222',
  },
  subtitle: {
    fontSize: 16,
    color: '#666666',
    marginTop: 8,
    marginBottom: 24,
  },

  // Form labels and text input fields
  label: {
    fontSize: 14,
    fontWeight: '500',
    color: '#222222',
    marginBottom: 6,
  },
  input: {
    backgroundColor: '#FFFFFF',
    borderWidth: 1,
    borderColor: '#DDDDDD',
    borderRadius: 10,
    padding: 14,
    fontSize: 16,
    marginBottom: 16,
    color: '#222222',
  },

  // Primary action button
  button: {
    backgroundColor: '#3659E3',
    padding: 16,
    borderRadius: 12,
    alignItems: 'center',
    marginTop: 12,
  },
  buttonText: {
    color: '#FFFFFF',
    fontSize: 16,
    fontWeight: 'bold',
  },

  // Form validation error message
  error: {
    color: '#C62828',
    marginBottom: 8,
  },
});