/**
 * Profile screen
 *
 * Displays the locally stored user profile and allows the user
 * to edit personal information and training experience.
 *
 * Changes are held in a temporary draft until explicitly saved.
 * Logging out removes the locally stored profile and returns
 * the user to the welcome screen.
 */

import { UserProfile, getUser, removeUser, saveUser } from '@/services/userStorage';
import { Ionicons } from '@expo/vector-icons';
import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

export default function ProfileScreen() {
    const router = useRouter();

    // Stored user profile and error feedback
    const [user, setUser] = useState<UserProfile | null>(null);
    const [error, setError] = useState('');

    // Editing state and temporary profile draft
    const [editing, setEditing] = useState(false);
    const [draft, setDraft] = useState<UserProfile | null>(null);

    // Reload the stored profile whenever the screen gains focus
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

    // Create a temporary copy of the profile for editing.
    // The stored profile remains unchanged until the draft is saved.
    function handleEdit() {
        if (!user) return;

        setDraft({ ...user });
        setEditing(true);
        setError('');
    }

    // Discard unsaved changes and return to read-only mode
    function handleCancel() {
        setEditing(false);
        setDraft(null);
        setError('');
    }

    // Validate and save the edited profile
    async function handleSave() {
        if (!draft) return;

        // Ensure that names are present and numerical values
        // are finite and positive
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
            // Persist the updated profile in local storage
            await saveUser(draft);

            // Update the displayed profile and exit editing mode
            setUser(draft);
            setEditing(false);
            setDraft(null);
            setError('');
        } catch {
            setError('Could not save changes.');
        }
    }

    // Remove the local user profile and return to onboarding.
    // This is a local logout, not a backend authentication operation.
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

                {/* Screen title */}
                <Text style={styles.title}>Profile</Text>

                {/* Display profile content when a user is available */}
                {user && (
                    <>
                        {/* Profile header with avatar, name and email */}
                        <View style={styles.header}>
                            <View style={styles.avatar}>
                                <Ionicons name="person-outline" size={40} color="#3659E3" />
                            </View>

                            {/* Switch between editable name fields and read-only text */}
                            {editing && draft ? (
                                <View style={styles.nameInputRow}>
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

                            {/* Email is currently read-only */}
                            <Text style={styles.email}>{user.email}</Text>
                        </View>

                        {/* Personal information card */}
                        <View style={styles.card}>
                            <Text style={styles.cardTitle}>Personal information</Text>

                            {/* Age */}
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

                            {/* Height */}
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

                            {/* Weight */}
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

                            {/* Training experience selection */}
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

                        {/* Enter editing mode */}
                        {!editing && (
                            <Pressable style={styles.editButton} onPress={handleEdit}>
                                <Text style={styles.editText}>Edit profile</Text>
                            </Pressable>
                        )}

                        {/* Save or discard changes while editing */}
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

                        {/* Logout is available outside editing mode */}
                        {!editing && (
                            <Pressable style={styles.logoutButton} onPress={handleLogout}>
                                <Text style={styles.logoutText}>Log out</Text>
                            </Pressable>
                        )}
                    </>
                )}

                {/* Display profile loading, saving or logout errors */}
                {error !== '' && (
                    <Text style={styles.error}>{error}</Text>
                )}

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
    title: {
        fontSize: 32,
        fontWeight: 'bold',
        color: '#222222',
    },

    // Profile header and avatar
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

    // Personal information card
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

    // Information rows, labels and displayed values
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

    // Editable name fields
    nameInputRow: {
        flexDirection: 'row',
        gap: 8,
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

    // Editable numerical fields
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

    // Training experience selection options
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

    // Edit and cancel buttons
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

    // Save changes button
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

    // Logout button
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

    // Error feedback
    error: {
        color: '#C62828',
        marginTop: 12,
    },
});