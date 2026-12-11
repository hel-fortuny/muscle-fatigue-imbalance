/**
 * Personal information screen
 *
 * Second step of the onboarding process. Collects the user's
 * physical characteristics and training experience.
 *
 * Validates the input, requests a user ID through the API service,
 * and stores the completed user profile locally. The user chooses
 * if they want to complete baseline skip for now before returning
 * to the home screen
 */

import { createProfile } from '@/services/api';
import { saveUser } from '@/services/userStorage';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, TextInput } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

export default function PersonalInfoScreen() {
  const router = useRouter();

  // Retrieve user information from the first registration step
  const { firstName, lastName, email } = useLocalSearchParams<{
    firstName: string;
    lastName: string;
    email: string;
  }>();

  // Personal information form state
  const [age, setAge] = useState('');
  const [height, setHeight] = useState('');
  const [weight, setWeight] = useState('');
  const [experience, setExperience] = useState('');

  // Form validation and profile creation feedback
  const [error, setError] = useState('');

  // Validate and complete the user profile
  async function handleComplete() {

    // Ensure that all required fields are present,
    // numerical values are finite and positive,
    // and a supported experience level has been selected
    if (
      !firstName || !lastName || !email ||
      !age || !height || !weight ||
      !Number.isFinite(Number(age)) ||
      !Number.isFinite(Number(height)) ||
      !Number.isFinite(Number(weight)) ||
      Number(age) <= 0 ||
      Number(height) <= 0 ||
      Number(weight) <= 0 ||
      (experience !== 'Beginner' &&
        experience !== 'Intermediate')
    ) {
      setError('Please fill in all fields correctly.');
      return;
    }

    try {
      // Request a user ID through the API service.
      // The service determines whether demo or backend logic is used.
      const response = await createProfile({
        name: `${firstName} ${lastName}`,
        age: Number(age),
        height: Number(height),
        weight: Number(weight),
        fitnessLevel: experience,
      });

      // Store the completed profile locally for use across the app
      await saveUser({
        userId: response.user_id,
        firstName,
        lastName,
        email,
        age: Number(age),
        height: Number(height),
        weight: Number(weight),
        experience,
        profileCompleted: true,
      });

      // Navigate to the baseline selection screen after profile creation.
      // Both experience levels complete this onboarding step,
      // but only Beginner users can normally skip the baseline.
      router.replace('/baseline-choice');

    } catch {
      // Handle errors during profile creation or local storage
      setError('Could not create profile. Please try again.');
    }
  }

  return (
    <SafeAreaView style={styles.container}>
      <ScrollView contentContainerStyle={styles.content}>

        {/* Back navigation */}
        <Pressable onPress={() => router.back()}>
          <Text style={styles.back}>← Back</Text>
        </Pressable>

        {/* Onboarding header and step indicator */}
        <Text style={styles.step}>Step 2 of 2</Text>
        <Text style={styles.title}>About you</Text>
        <Text style={styles.subtitle}>
          Personalise your training experience.
        </Text>

        {/* Physical characteristics */}
        <Text style={styles.label}>Age (years)</Text>
        <TextInput
          style={styles.input}
          value={age}
          onChangeText={setAge}
          keyboardType="numeric"
          placeholder="Age"
        />

        <Text style={styles.label}>Height (cm)</Text>
        <TextInput
          style={styles.input}
          value={height}
          onChangeText={setHeight}
          keyboardType="numeric"
          placeholder="Height"
        />

        <Text style={styles.label}>Weight (kg)</Text>
        <TextInput
          style={styles.input}
          value={weight}
          onChangeText={setWeight}
          keyboardType="numeric"
          placeholder="Weight"
        />

        {/* Training experience selection */}
        <Text style={styles.label}>Training experience</Text>

        {['Beginner', 'Intermediate'].map((level) => (
          <Pressable
            key={level}
            style={[
              styles.option,
              experience === level && styles.selectedOption
            ]}
            onPress={() => setExperience(level)}
          >
            <Text style={styles.optionText}>{level}</Text>
          </Pressable>
        ))}

        {/* Display validation or profile creation errors */}
        {error !== '' && (
          <Text style={styles.error}>{error}</Text>
        )}

        {/* Complete onboarding and save the user profile */}
        <Pressable style={styles.button} onPress={handleComplete}>
          <Text style={styles.buttonText}>Complete profile</Text>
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

  // Onboarding header and step indicator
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

  // Form labels and numerical input fields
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

  // Training experience selection options
  option: {
    backgroundColor: '#FFFFFF',
    borderWidth: 1,
    borderColor: '#DDDDDD',
    borderRadius: 10,
    padding: 14,
    marginBottom: 10,
  },
  selectedOption: {
    borderColor: '#3659E3',
    backgroundColor: '#E8EDFF',
  },
  optionText: {
    fontSize: 16,
    color: '#222222',
  },

  // Primary action button
  button: {
    backgroundColor: '#3659E3',
    padding: 16,
    borderRadius: 12,
    alignItems: 'center',
    marginTop: 16,
  },
  buttonText: {
    color: '#FFFFFF',
    fontSize: 16,
    fontWeight: 'bold',
  },

  // Error message
  error: {
    color: '#C62828',
    marginTop: 8,
  },
});