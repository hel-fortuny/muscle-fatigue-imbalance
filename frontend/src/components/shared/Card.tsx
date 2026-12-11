import type { ReactNode } from 'react';
import { StyleSheet, View } from 'react-native';


// ==================================================
// COMPONENT PROPERTIES
// ==================================================

type Props = {
    children: ReactNode;
};


// ==================================================
// SHARED CARD COMPONENT
// ==================================================

// Provide a consistent container for information,
// results and other screen-specific content.
export default function Card({ children }: Props) {
    return (
        <View style={styles.card}>
            {/* Render the content provided by the parent screen. */}
            {children}
        </View>
    );
}


// ==================================================
// COMPONENT STYLING
// ==================================================

const styles = StyleSheet.create({

    // Shared card appearance
    card: {
        backgroundColor: '#FFFFFF',
        borderRadius: 16,
        padding: 20,
        width: '100%',
        gap: 12,
        borderWidth: 1,
        borderColor: '#E8E8E8',
    },
});