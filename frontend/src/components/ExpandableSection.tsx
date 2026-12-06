/**
 * Expandable section component
 *
 * Reusable UI component for displaying collapsible content.
 * Used to organize detailed analysis results into separate sections.
 *
 * Supports two modes:
 *
 * - Controlled: the parent component manages the expanded state
 *   through the expanded and onToggle props.
 *
 * - Uncontrolled: the component manages its own expanded state
 *   internally.
 *
 * Includes accessibility properties to communicate the expanded
 * state to assistive technologies.
 */

import { Ionicons } from '@expo/vector-icons';
import { ReactNode, useState } from 'react';
import {
    Pressable,
    StyleSheet,
    Text,
    View,
} from 'react-native';

// Component properties
type Props = {
    title: string;
    icon: keyof typeof Ionicons.glyphMap;
    children: ReactNode;

    // Optional properties for parent-controlled expansion
    expanded?: boolean;
    onToggle?: () => void;
};

export default function ExpandableSection({
    title,
    icon,
    children,
    expanded: controlledExpanded,
    onToggle,
}: Props) {

    // Internal state used when expansion is not controlled by the parent
    const [localExpanded, setLocalExpanded] = useState(false);

    // Prioritize the expanded state provided by the parent
    const expanded = controlledExpanded ?? localExpanded;

    // Delegate toggling to the parent when a callback is provided.
    // Otherwise, update the internal expanded state.
    function handleToggle() {
        if (onToggle) {
            onToggle();
        } else {
            setLocalExpanded(previous => !previous);
        }
    }

    return (
        <View style={styles.card}>

            {/* Pressable section header */}
            <Pressable
                style={styles.header}
                onPress={handleToggle}
                accessibilityRole="button"
                accessibilityState={{ expanded }}
            >
                {/* Section icon */}
                <Ionicons
                    name={icon}
                    size={24}
                    color="#3659E3"
                />

                <Text style={styles.title}>
                    {title}
                </Text>

                {/* Chevron indicates whether the section is expanded */}
                <Ionicons
                    name={expanded ? 'chevron-up' : 'chevron-down'}
                    size={22}
                    color="#666666"
                />
            </Pressable>

            {/* Render section content only when expanded */}
            {expanded && (
                <View style={styles.body}>
                    {children}
                </View>
            )}
        </View>
    );
}

// Component styling
const styles = StyleSheet.create({

    // Outer section card
    card: {
        backgroundColor: '#FFFFFF',
        borderRadius: 16,
        padding: 20,
    },

    // Interactive header and section title
    header: {
        flexDirection: 'row',
        alignItems: 'center',
        gap: 12,
    },
    title: {
        flex: 1,
        fontSize: 18,
        fontWeight: '600',
        color: '#222222',
    },

    // Expanded content area and separating border
    body: {
        marginTop: 16,
        paddingTop: 16,
        borderTopWidth: 1,
        borderTopColor: '#EEEEEE',
        gap: 16,
    },
});