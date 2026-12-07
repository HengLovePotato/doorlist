import { StyleSheet, Text, View } from 'react-native';
import type { Seats } from '@/api/types';
import { seatsLabel } from '@/lib/format';
import { colors, font, radius } from '@/theme';

/** Seats taken (orange) with the share already through the door (teal). */
export function SeatBar({ seats, showArrived = false }: { seats: Seats; showArrived?: boolean }) {
  const pct = (n: number) =>
    `${Math.min(100, Math.round((n / Math.max(seats.capacity, 1)) * 100))}%` as const;
  return (
    <View style={{ gap: 6 }}>
      <View
        style={styles.track}
        accessibilityRole="progressbar"
        accessibilityLabel={`${seats.taken} of ${seats.capacity} seats taken`}
        accessibilityValue={{ min: 0, max: seats.capacity, now: seats.taken }}
      >
        <View style={[styles.fill, { width: pct(seats.taken) }]} />
        {showArrived ? <View style={[styles.arrived, { width: pct(seats.checkedIn) }]} /> : null}
      </View>
      <Text style={font.small}>
        {seatsLabel(seats)}
        {showArrived && seats.checkedIn > 0 ? ` · ${seats.checkedIn} arrived` : ''}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  track: {
    height: 8,
    borderRadius: radius.pill,
    backgroundColor: colors.surfaceAlt,
    overflow: 'hidden',
    borderWidth: 1,
    borderColor: colors.border,
  },
  fill: {
    position: 'absolute',
    left: 0,
    top: 0,
    bottom: 0,
    backgroundColor: colors.primary,
    borderRadius: radius.pill,
  },
  arrived: {
    position: 'absolute',
    left: 0,
    top: 0,
    bottom: 0,
    backgroundColor: colors.success,
    borderRadius: radius.pill,
  },
});
