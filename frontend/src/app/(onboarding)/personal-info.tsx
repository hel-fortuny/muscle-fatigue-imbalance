import { createProfile } from '@/services/api';
import { saveUser } from '@/services/userStorage';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, TextInput } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

export default function PersonalInfoScreen() {
  const router = useRouter();
  const { firstName, lastName, email } = useLocalSearchParams<{
    firstName: string;
    lastName: string;
    email: string;
  }>();

  const [age, setAge] = useState('');
  const [height, setHeight] = useState('');
  const [weight, setWeight] = useState('');
  const [experience, setExperience] = useState('');
  const [error, setError] = useState('');

  async function handleComplete() {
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
      const response = await createProfile({
        name: `${firstName} ${lastName}`,
        age: Number(age),
        height: Number(height),
        weight: Number(weight),
        fitnessLevel: experience,
      });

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

      router.replace('/');

    } catch {
      setError('Could not create profile. Please try again.');
    }
  }

  return (
    <SafeAreaView style={styles.container}>
      <ScrollView contentContainerStyle={styles.content}>

        <Pressable onPress={() => router.back()}>
          <Text style={styles.back}>← Back</Text>
        </Pressable>

        <Text style={styles.step}>Step 2 of 2</Text>
        <Text style={styles.title}>About you</Text>
        <Text style={styles.subtitle}>
          Personalise your training experience.
        </Text>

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

        {error !== '' && (
          <Text style={styles.error}>{error}</Text>
        )}

        <Pressable style={styles.button} onPress={handleComplete}>
          <Text style={styles.buttonText}>Complete profile</Text>
        </Pressable>

      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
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
  back: {
    color: '#3659E3',
    fontSize: 16,
    marginBottom: 24,
  },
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
  error: {
    color: '#C62828',
    marginTop: 8,
  },
});