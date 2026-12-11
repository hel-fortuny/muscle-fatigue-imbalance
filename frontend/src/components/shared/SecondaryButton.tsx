import { Pressable, StyleSheet, Text } from 'react-native';


// ==================================================
// COMPONENT PROPERTIES
// ==================================================

type Props = {
    title: string;
    onPress: () => void;
    disabled?: boolean;
};


// ==================================================
// SHARED SECONDARY BUTTON
// ==================================================

// Provide a consistent secondary action button across
// Beginner and Intermediate interfaces.
export default function SecondaryButton({
    title,
    onPress,
    disabled = false,
}: Props) {

    return (
        <Pressable
            onPress={onPress}
            disabled={disabled}
            accessibilityRole="button"
            accessibilityState={{ disabled }}
            style={({ pressed }) => [
                styles.button,

                // Provide visual feedback when pressed.
                pressed && styles.pressed,

                // Indicate when the button is unavailable.
                disabled && styles.disabled,
            ]}
        >
            <Text style={styles.buttonText}>
                {title}
            </Text>
        </Pressable>
    );
}


// ==================================================
// COMPONENT STYLING
// ==================================================

const styles = StyleSheet.create({

    button: {
        paddingVertical: 12,
        paddingHorizontal: 16,
        minHeight: 44,
        justifyContent: 'center',
        alignItems: 'center',
        width: '100%',
    },

    buttonText: {
        fontSize: 14,
        color: '#3659E3',
        fontWeight: '600',
        textAlign: 'center',
    },

    pressed: {
        opacity: 0.7,
    },

    disabled: {
        opacity: 0.5,
    },
});