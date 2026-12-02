
import { getUser } from '@/services/userStorage';
import { useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { Pressable, StyleSheet, Text } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

export default function HomeScreen() {
  const router = useRouter();
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function checkUser() {
      try {
        const user = await getUser();

        if (!user || !user.profileCompleted) {
          router.replace('/welcome');
        } else {
          setLoading(false);
        }
      } catch (error) {
        console.error(error);
        router.replace('/welcome');
      }
    }

    checkUser();
  }, [router]);


  if (loading) {
    return null;
  }
  return (
    <SafeAreaView style={styles.container}>
      <Text style={styles.title}>Muscle App</Text>

      <Text style={styles.subtitle}>
        Track your muscle activity and improve your training.
      </Text>

      <Pressable style={styles.button}>
        <Text style={styles.buttonText}>Start workout</Text>
      </Pressable>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#F5F5F5',
    justifyContent: 'center',
    alignItems: 'center',
    padding: 24,
  },
  title: {
    fontSize: 32,
    fontWeight: 'bold',
    color: '#222222',
  },
  subtitle: {
    fontSize: 16,
    color: '#666666',
    textAlign: 'center',
    marginTop: 12,
    marginBottom: 32,
  },
  button: {
    backgroundColor: '#3659E3',
    paddingVertical: 16,
    paddingHorizontal: 32,
    borderRadius: 12,
  },
  buttonText: {
    color: '#FFFFFF',
    fontSize: 16,
    fontWeight: 'bold',
  },

});
