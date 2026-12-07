import { StyleSheet, Text, View } from 'react-native';
import Ionicons from '@expo/vector-icons/Ionicons';
import { colors } from '@/theme';

/** The app mark drawn with views (no SVG dependency): an orange tile with a door. */
export function Logo({ size = 56, showName = false }: { size?: number; showName?: boolean }) {
  const door = size * 0.42;
  return (
    <View style={styles.row} accessibilityLabel="Doorlist">
      <View style={[styles.tile, { width: size, height: size, borderRadius: size * 0.22 }]}>
        <View
          style={[
            styles.door,
            {
              width: door,
              height: door * 1.35,
              borderTopLeftRadius: door / 2,
              borderTopRightRadius: door / 2,
            },
          ]}
        >
          <Ionicons name="checkmark" size={door * 0.7} color={colors.success} />
        </View>
        <View style={[styles.step, { width: size * 0.56, height: size * 0.06 }]} />
      </View>
      {showName ? <Text style={[styles.name, { fontSize: size * 0.5 }]}>Doorlist</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  tile: {
    backgroundColor: colors.primary,
    alignItems: 'center',
    justifyContent: 'flex-end',
    paddingBottom: '14%',
  },
  door: { backgroundColor: colors.bg, alignItems: 'center', justifyContent: 'center' },
  step: { backgroundColor: colors.ink, borderRadius: 99 },
  name: { fontWeight: '800', color: colors.text, letterSpacing: -0.5 },
});
