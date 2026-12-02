import AsyncStorage from '@react-native-async-storage/async-storage';

export type UserProfile = {
  userId: string;
  firstName: string;
  lastName: string;
  email: string;
  age: number;
  height: number;
  weight: number;
  experience: 'Beginner' | 'Intermediate';
  profileCompleted: boolean;
  baselineCompleted?: boolean;
  baselineSessionId?: string;
  baselineCompletedAt?: string;
};

const USER_KEY = 'userProfile';

export async function saveUser(profile: UserProfile) {
  await AsyncStorage.setItem(USER_KEY, JSON.stringify(profile));
}

export async function getUser(): Promise<UserProfile | null> {
  const data = await AsyncStorage.getItem(USER_KEY);
  return data ? JSON.parse(data) : null;
}

export async function removeUser() {
  await AsyncStorage.removeItem(USER_KEY);
}

export async function markBaselineCompleted(sessionId: string) {
  const user = await getUser();

  if (!user) {
    throw new Error('No user profile found.');
  }

  await saveUser({
    ...user,
    baselineCompleted: true,
    baselineSessionId: sessionId,
    baselineCompletedAt: new Date().toISOString(),
  });
}