import { useRouter } from 'expo-router';
import { Pressable, StyleSheet, Text } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

export default function WelcomeScreen() {
  const router = useRouter();
  return (
    <SafeAreaView style={styles.container}>

      <Text style={styles.title}>Muscle App</Text>

      <Text style={styles.subtitle}>
        Train smarter. Understand your muscles.
      </Text>

      <Pressable
      style={styles.registerButton}
      onPress={() => router.push('/register')}
>
  <Text style={styles.registerText}>Create account</Text>
</Pressable>

      <Pressable style={styles.loginButton}>
        <Text style={styles.loginText}>Log in</Text>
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
    fontSize: 36,
    fontWeight: 'bold',
    color: '#222222',
  },
  subtitle: {
    fontSize: 16,
    color: '#666666',
    textAlign: 'center',
    marginTop: 12,
    marginBottom: 48,
  },
  registerButton: {
    backgroundColor: '#3659E3',
    width: '100%',
    padding: 16,
    borderRadius: 12,
    alignItems: 'center',
  },
  registerText: {
    color: '#FFFFFF',
    fontSize: 16,
    fontWeight: 'bold',
  },
  loginButton: {
    width: '100%',
    padding: 16,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: '#3659E3',
    alignItems: 'center',
    marginTop: 12,
  },
  loginText: {
    color: '#3659E3',
    fontSize: 16,
    fontWeight: 'bold',
  },
});