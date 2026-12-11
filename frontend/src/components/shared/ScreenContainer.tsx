import type { ReactNode } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';


// ==================================================
// COMPONENT PROPERTIES
// ==================================================

type Props = {
    children: ReactNode;
};


// ==================================================
// SHARED SCREEN CONTAINER
// ==================================================

// Provide a consistent layout for Beginner and Intermediate
// screens across mobile devices and web browsers.
export default function ScreenContainer({ children }: Props) {
    return (
        <SafeAreaView
            style={styles.container}
            edges={['top', 'left', 'right']}
        >
            {/* Allow scrolling when the content exceeds
                the available screen height. */}
            <ScrollView
                contentContainerStyle={styles.scrollContent}
                showsVerticalScrollIndicator={false}
            >
                {/* Limit the content width on larger screens
                    while keeping it responsive on mobile. */}
                <View style={styles.content}>
                    {children}
                </View>
            </ScrollView>
        </SafeAreaView>
    );
}


// ==================================================
// COMPONENT STYLING
// ==================================================

const styles = StyleSheet.create({

    // Shared screen background
    container: {
        flex: 1,
        backgroundColor: '#F5F5F5',
    },

    // Scrollable area with horizontal margins
    scrollContent: {
        flexGrow: 1,
        alignItems: 'center',
        padding: 24,
    },

    // Responsive content width
    content: {
        width: '100%',
        maxWidth: 450,
        gap: 20,
    },
});