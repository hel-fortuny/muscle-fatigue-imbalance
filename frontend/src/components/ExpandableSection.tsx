import { Ionicons } from '@expo/vector-icons';
import { ReactNode, useState } from 'react';
import {
    Pressable,
    StyleSheet,
    Text,
    View,
} from 'react-native';

type Props = {
    title: string;
    icon: keyof typeof Ionicons.glyphMap;
    children: ReactNode;
};

export default function ExpandableSection({
    title,
    icon,
    children,
}: Props) {
    const [expanded, setExpanded] = useState(false);

    return (
        <View style={styles.card}>
            <Pressable
                style={styles.header}
                onPress={() => setExpanded(!expanded)}
                accessibilityRole="button"
                accessibilityState={{ expanded }}
            >
                <Ionicons
                    name={icon}
                    size={24}
                    color="#3659E3"
                />

                <Text style={styles.title}>
                    {title}
                </Text>

                <Ionicons
                    name={expanded ? 'chevron-up' : 'chevron-down'}
                    size={22}
                    color="#666666"
                />
            </Pressable>

            {expanded && (
                <View style={styles.body}>
                    {children}
                </View>
            )}
        </View>
    );
}

const styles = StyleSheet.create({
    card: {
        backgroundColor: '#FFFFFF',
        borderRadius: 16,
        padding: 20,
    },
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
    body: {
        marginTop: 16,
        paddingTop: 16,
        borderTopWidth: 1,
        borderTopColor: '#EEEEEE',
        gap: 16,
    },
});