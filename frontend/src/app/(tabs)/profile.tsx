import { UserProfile, getUser, removeUser, saveUser } from '@/services/userStorage';
import { Ionicons } from '@expo/vector-icons';
import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

export default function ProfileScreen() {
    const router = useRouter();
    const [user, setUser] = useState<UserProfile | null>(null);
    const [error, setError] = useState('');
    const [editing, setEditing] = useState(false);
    const [draft, setDraft] = useState<UserProfile | null>(null);

    useFocusEffect(
        useCallback(() => {
            async function loadUser() {
                try {
                    const savedUser = await getUser();
                    setUser(savedUser);
                } catch {
                    setError('Could not load profile.');
                }
            }

            loadUser();
        }, [])
    );


    function handleEdit() {
        if (!user) return;

        setDraft({ ...user });
        setEditing(true);
        setError('');
    }

    function handleCancel() {
        setEditing(false);
        setDraft(null);
        setError('');
    }

    async function handleSave() {
        if (!draft) return;

        if (
            !draft.firstName.trim() ||
            !draft.lastName.trim() ||
            !Number.isFinite(draft.age) ||
            !Number.isFinite(draft.height) ||
            !Number.isFinite(draft.weight) ||
            draft.age <= 0 ||
            draft.height <= 0 ||
            draft.weight <= 0
        ) {
            setError('Please enter valid information.');
            return;
        }

        try {
            await saveUser(draft);
            setUser(draft);
            setEditing(false);
            setDraft(null);
            setError('');
        } catch {
            setError('Could not save changes.');
        }
    }


    async function handleLogout() {
        try {
            await removeUser();
            setUser(null);
            router.replace('/welcome');
        } catch {
            setError('Could not log out.');
        }
    }

    return (
        <SafeAreaView style={styles.container}>
            <ScrollView contentContainerStyle={styles.content}>

                <Text style={styles.title}>Profile</Text>

                {user && (
                    <>
                        <View style={styles.header}>
                            <View style={styles.avatar}>
                                <Ionicons name="person-outline" size={40} color="#3659E3" />
                            </View>

                            {editing && draft ? (
                                <View style={{ flexDirection: 'row', gap: 8 }}>
                                    <TextInput
                                        style={styles.nameInput}
                                        value={draft.firstName}
                                        onChangeText={(text) =>
                                            setDraft({ ...draft, firstName: text })
                                        }
                                    />

                                    <TextInput
                                        style={styles.nameInput}
                                        value={draft.lastName}
                                        onChangeText={(text) =>
                                            setDraft({ ...draft, lastName: text })
                                        }
                                    />
                                </View>
                            ) : (
                                <Text style={styles.name}>
                                    {user.firstName} {user.lastName}
                                </Text>
                            )}

                            <Text style={styles.email}>{user.email}</Text>
                        </View>

                        <View style={styles.card}>
                            <Text style={styles.cardTitle}>Personal information</Text>

                            <View style={styles.infoRow}>
                                <Text style={styles.label}>Age</Text>

                                {editing && draft ? (
                                    <TextInput
                                        style={styles.inlineInput}
                                        keyboardType="numeric"
                                        value={draft.age === 0 ? '' : String(draft.age)}
                                        onChangeText={(text) =>
                                            setDraft({ ...draft, age: Number(text) })
                                        }
                                    />
                                ) : (
                                    <Text style={styles.value}>{user.age} years</Text>
                                )}
                            </View>

                            <View style={styles.infoRow}>
                                <Text style={styles.label}>Height</Text>

                                {editing && draft ? (
                                    <TextInput
                                        style={styles.inlineInput}
                                        keyboardType="numeric"
                                        value={draft.height === 0 ? '' : String(draft.height)}
                                        onChangeText={(text) =>
                                            setDraft({ ...draft, height: Number(text) })
                                        }
                                    />
                                ) : (
                                    <Text style={styles.value}>{user.height} cm</Text>
                                )}
                            </View>

                            <View style={styles.infoRow}>
                                <Text style={styles.label}>Weight</Text>

                                {editing && draft ? (
                                    <TextInput
                                        style={styles.inlineInput}
                                        keyboardType="numeric"
                                        value={draft.weight === 0 ? '' : String(draft.weight)}
                                        onChangeText={(text) =>
                                            setDraft({ ...draft, weight: Number(text) })
                                        }
                                    />
                                ) : (
                                    <Text style={styles.value}>{user.weight} kg</Text>
                                )}
                            </View>

                            <View style={styles.infoRow}>
                                <Text style={styles.label}>Training experience</Text>

                                {editing && draft ? (
                                    <View>
                                        {(['Beginner', 'Intermediate'] as const).map((level) => (
                                            <Pressable
                                                key={level}
                                                style={[
                                                    styles.option,
                                                    draft.experience === level && styles.selectedOption,
                                                ]}
                                                onPress={() =>
                                                    setDraft({ ...draft, experience: level })
                                                }
                                            >
                                                <Text style={styles.value}>{level}</Text>
                                            </Pressable>
                                        ))}
                                    </View>
                                ) : (
                                    <Text style={styles.value}>{user.experience}</Text>
                                )}
                            </View>
                        </View>

                        {!editing && (
                            <Pressable style={styles.editButton} onPress={handleEdit}>
                                <Text style={styles.editText}>Edit profile</Text>
                            </Pressable>
                        )}

                        {editing && (
                            <>
                                <Pressable style={styles.saveButton} onPress={handleSave}>
                                    <Text style={styles.saveText}>Save changes</Text>
                                </Pressable>

                                <Pressable style={styles.editButton} onPress={handleCancel}>
                                    <Text style={styles.editText}>Cancel</Text>
                                </Pressable>
                            </>
                        )}

                        {!editing && (
                            <Pressable style={styles.logoutButton} onPress={handleLogout}>
                                <Text style={styles.logoutText}>Log out</Text>
                            </Pressable>
                        )}
                    </>
                )}

                {error !== '' && (
                    <Text style={styles.error}>{error}</Text>
                )}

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
    title: {
        fontSize: 32,
        fontWeight: 'bold',
        color: '#222222',
    },
    header: {
        alignItems: 'center',
        marginVertical: 32,
    },
    avatar: {
        width: 90,
        height: 90,
        borderRadius: 45,
        backgroundColor: '#E8EDFF',
        justifyContent: 'center',
        alignItems: 'center',
        marginBottom: 16,
    },
    name: {
        fontSize: 24,
        fontWeight: 'bold',
        color: '#222222',
    },
    email: {
        fontSize: 14,
        color: '#666666',
        marginTop: 6,
    },
    card: {
        backgroundColor: '#FFFFFF',
        borderRadius: 16,
        padding: 20,
    },
    cardTitle: {
        fontSize: 18,
        fontWeight: 'bold',
        color: '#222222',
        marginBottom: 12,
    },
    infoRow: {
        flexDirection: 'row',
        justifyContent: 'space-between',
        paddingVertical: 16,
        borderBottomWidth: 1,
        borderBottomColor: '#EEEEEE',
    },
    label: {
        fontSize: 14,
        color: '#666666',
    },
    value: {
        fontSize: 14,
        fontWeight: '500',
        color: '#222222',
    },
    logoutButton: {
        borderWidth: 1,
        borderColor: '#C62828',
        borderRadius: 12,
        padding: 16,
        alignItems: 'center',
        marginTop: 24,
    },
    logoutText: {
        color: '#C62828',
        fontSize: 16,
        fontWeight: 'bold',
    },
    error: {
        color: '#C62828',
        marginTop: 12,
    },
    editButton: {
        borderWidth: 1,
        borderColor: '#3659E3',
        borderRadius: 12,
        padding: 16,
        alignItems: 'center',
        marginTop: 16,
    },
    editText: {
        color: '#3659E3',
        fontSize: 16,
        fontWeight: 'bold',
    },
    input: {
        backgroundColor: '#FFFFFF',
        borderWidth: 1,
        borderColor: '#DDDDDD',
        borderRadius: 10,
        padding: 14,
        fontSize: 16,
        marginTop: 6,
        marginBottom: 16,
        color: '#222222',
    },
    option: {
        borderWidth: 1,
        borderColor: '#DDDDDD',
        borderRadius: 10,
        padding: 14,
        marginTop: 10,
    },
    selectedOption: {
        backgroundColor: '#E8EDFF',
        borderColor: '#3659E3',
    },
    saveButton: {
        backgroundColor: '#3659E3',
        borderRadius: 12,
        padding: 16,
        alignItems: 'center',
        marginTop: 24,
    },
    saveText: {
        color: '#FFFFFF',
        fontSize: 16,
        fontWeight: 'bold',
    },
    inlineInput: {
        borderWidth: 1,
        borderColor: '#DDDDDD',
        borderRadius: 8,
        padding: 8,
        width: 90,
        fontSize: 14,
        textAlign: 'right',
        color: '#222222',
    },
    nameInput: {
        borderWidth: 1,
        borderColor: '#DDDDDD',
        borderRadius: 8,
        padding: 10,
        width: 130,
        fontSize: 18,
        textAlign: 'center',
        color: '#222222',
    },
});