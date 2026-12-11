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
// SHARED PRIMARY BUTTON
// ==================================================

// Provide a consistent primary action button across
// Beginner and Intermediate interfaces.
export default function PrimaryButton({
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
        backgroundColor: '#3659E3',
        paddingVertical: 16,
        paddingHorizontal: 24,
        borderRadius: 12,
        alignItems: 'center',
        width: '100%',
    },

    buttonText: {
        color: '#FFFFFF',
        fontSize: 16,
        fontWeight: 'bold',
        textAlign: 'center',
    },

    pressed: {
        opacity: 0.8,
    },

    disabled: {
        opacity: 0.5,
    },
});