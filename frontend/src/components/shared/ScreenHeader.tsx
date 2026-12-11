import { StyleSheet, Text, View } from 'react-native';


// ==================================================
// COMPONENT PROPERTIES
// ==================================================

type Props = {
    title: string;
    subtitle?: string;
};


// ==================================================
// SHARED SCREEN HEADER
// ==================================================

// Provide consistent screen titles and optional subtitles
// across Beginner and Intermediate interfaces.
export default function ScreenHeader({
    title,
    subtitle,
}: Props) {

    return (
        <View style={styles.container}>

            {/* Display the main screen title. */}
            <Text
                style={styles.title}
                accessibilityRole="header"
            >
                {title}
            </Text>

            {/* Only display a subtitle if one is provided. */}
            {subtitle ? (
                <Text style={styles.subtitle}>
                    {subtitle}
                </Text>
            ) : null}

        </View>
    );
}


// ==================================================
// COMPONENT STYLING
// ==================================================

const styles = StyleSheet.create({

    // Header layout
    container: {
        width: '100%',
        gap: 8,
    },

    // Main screen title
    title: {
        fontSize: 28,
        fontWeight: 'bold',
        color: '#222222',
    },

    // Optional introductory text
    subtitle: {
        fontSize: 16,
        color: '#666666',
        lineHeight: 24,
    },
});