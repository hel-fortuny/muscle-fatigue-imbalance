import { UserProfile } from '@/services/userStorage';
import { useRouter } from 'expo-router';
import { Pressable, StyleSheet, Text } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

type Props = {
    user: UserProfile;
};

export default function IntermediateHome({ user }: Props) {
    const router = useRouter();

    return (
        // IntermediateHome.tsx
        <SafeAreaView style={styles.container}>
            <Text style={styles.title}>Muscle App – Intermediate</Text>

            <Text style={styles.subtitle}>
                Track your muscle activity and improve your training.
            </Text>

            {user.baselineCompleted ? (
                <>
                    <Text style={styles.baselineStatus}>
                        Baseline completed
                    </Text>

                    <Pressable
                        style={styles.button}
                        onPress={() => router.push('/workout')}
                    >
                        <Text style={styles.buttonText}>
                            Start workout
                        </Text>
                    </Pressable>

                    <Pressable
                        onPress={() => router.push('/baseline-intro')}
                    >
                        <Text style={styles.secondaryButtonText}>
                            Repeat baseline
                        </Text>
                    </Pressable>
                </>
            ) : (
                <>
                    <Text style={styles.baselineStatus}>
                        Complete your baseline before your first workout.
                    </Text>

                    <Pressable
                        style={styles.button}
                        onPress={() => router.push('/baseline-intro')}
                    >
                        <Text style={styles.buttonText}>
                            Start baseline
                        </Text>
                    </Pressable>
                </>
            )}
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
    baselineStatus: {
        fontSize: 16,
        color: '#666666',
        textAlign: 'center',
        marginBottom: 20,
    },
    secondaryButtonText: {
        fontSize: 14,
        color: '#3659E3',
        fontWeight: '600',
        marginTop: 20,
    },
});