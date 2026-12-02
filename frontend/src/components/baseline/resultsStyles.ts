import { StyleSheet } from 'react-native';

export const styles = StyleSheet.create({
    container: {
        flex: 1,
        backgroundColor: '#F5F5F5',
    },
    content: {
        padding: 24,
        gap: 20,
        width: '100%',
        maxWidth: 600,
        alignSelf: 'center',
    },
    header: {
        alignItems: 'center',
        gap: 12,
        marginBottom: 8,
    },
    title: {
        fontSize: 28,
        fontWeight: 'bold',
        color: '#222222',
        textAlign: 'center',
    },
    description: {
        fontSize: 16,
        color: '#666666',
        textAlign: 'center',
        lineHeight: 24,
    },
    card: {
        backgroundColor: '#FFFFFF',
        borderRadius: 16,
        padding: 20,
        gap: 12,
    },
    cardTitle: {
        fontSize: 20,
        fontWeight: '600',
        color: '#222222',
    },
    button: {
        backgroundColor: '#3659E3',
        borderRadius: 12,
        padding: 16,
        alignItems: 'center',
    },
    buttonText: {
        color: '#FFFFFF',
        fontSize: 16,
        fontWeight: '600',
    },
    statsRow: {
        flexDirection: 'row',
        gap: 16,
    },
    statItem: {
        flex: 1,
        backgroundColor: '#F5F5F5',
        borderRadius: 12,
        padding: 16,
        gap: 6,
    },
    statValue: {
        fontSize: 30,
        fontWeight: 'bold',
        color: '#222222',
    },
    statLabel: {
        fontSize: 14,
        color: '#666666',
    },
    takeawayRow: {
        flexDirection: 'row',
        alignItems: 'flex-start',
        gap: 12,
        paddingVertical: 8,
    },
    takeawayText: {
        flex: 1,
        fontSize: 15,
        lineHeight: 23,
        color: '#444444',
    },
    sectionLabel: {
        fontSize: 16,
        fontWeight: '600',
        color: '#222222',
    },
    smallDescription: {
        fontSize: 14,
        color: '#666666',
        lineHeight: 21,
    },
    analysisImage: {
        width: '100%',
        height: 300,
        borderRadius: 8,
    },
    barRow: {
        gap: 8,
    },
    barHeader: {
        flexDirection: 'row',
        justifyContent: 'space-between',
        alignItems: 'center',
    },
    barTrack: {
        height: 12,
        backgroundColor: '#DDDDDD',
        borderRadius: 6,
        overflow: 'hidden',
    },
    barFill: {
        height: '100%',
        backgroundColor: '#3659E3',
        borderRadius: 6,
    },
    sectionDivider: {
        height: 1,
        backgroundColor: '#EEEEEE',
        marginVertical: 8,
    },
    setSelector: {
        flexDirection: 'row',
        flexWrap: 'wrap',
        gap: 8,
    },
    setOption: {
        flex: 1,
        minWidth: 75,
        paddingVertical: 12,
        paddingHorizontal: 8,
        backgroundColor: '#F5F5F5',
        borderRadius: 10,
        alignItems: 'center',
    },
    selectedSetOption: {
        backgroundColor: '#3659E3',
    },
    setOptionText: {
        fontSize: 13,
        fontWeight: '600',
        color: '#666666',
    },
    selectedSetOptionText: {
        color: '#FFFFFF',
    },
    overallCard: {
        backgroundColor: '#F5F5F5',
        borderRadius: 12,
        padding: 16,
        gap: 6,
    },
    performanceGrid: {
        flexDirection: 'row',
        gap: 12,
    },
});