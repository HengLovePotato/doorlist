import { Link } from 'expo-router';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import type { EventDetail } from '@/api/types';
import { formatTime, relativeStart, statusLabel } from '@/lib/format';
import { colors, font, radius, space } from '@/theme';
import { SeatBar } from './SeatBar';
import { Badge } from './ui';

function dateParts(iso: string, timeZone: string) {
  const d = new Date(iso);
  const get = (opts: Intl.DateTimeFormatOptions) => {
    try {
      return new Intl.DateTimeFormat('en-GB', { ...opts, timeZone }).format(d);
    } catch {
      return new Intl.DateTimeFormat('en-GB', opts).format(d);
    }
  };
  return {
    day: get({ day: 'numeric' }),
    month: get({ month: 'short' }).toUpperCase(),
    weekday: get({ weekday: 'short' }),
  };
}

const roleLabel = { host: 'Hosting', cohost: 'Co-host', door: 'Door staff' } as const;

export function EventCard({ event, showRole = false }: { event: EventDetail; showRole?: boolean }) {
  const { day, month, weekday } = dateParts(event.startsAt, event.timezone);
  const rsvp = event.myRsvp && event.myRsvp.status !== 'cancelled' ? event.myRsvp : null;
  const cancelled = event.status === 'cancelled';
  return (
    <Link href={`/event/${event.id}`} asChild>
      <Pressable
        accessibilityRole="link"
        accessibilityLabel={`${event.title}, ${weekday} ${day} ${month}`}
        style={styles.card}
      >
        <View style={styles.inner}>
          <View style={styles.date}>
            <Text style={styles.month}>{month}</Text>
            <Text style={styles.day}>{day}</Text>
            <Text style={styles.weekday}>{weekday}</Text>
          </View>
          <View style={styles.body}>
            <Text style={[font.heading, cancelled && styles.struck]} numberOfLines={2}>
              {event.title}
            </Text>
            <Text style={font.small} numberOfLines={1}>
              {formatTime(event.startsAt, event.timezone)} · {event.venue}
            </Text>
            <View style={styles.badges}>
              {cancelled ? <Badge label="Cancelled" tone="danger" /> : null}
              {showRole && event.myRole ? (
                <Badge label={roleLabel[event.myRole]} tone="primary" />
              ) : null}
              {rsvp ? (
                <Badge
                  label={
                    rsvp.status === 'waitlisted' && rsvp.waitlistPosition
                      ? `Waitlist #${rsvp.waitlistPosition}`
                      : statusLabel[rsvp.status]
                  }
                  tone={rsvp.status === 'waitlisted' ? 'warn' : 'success'}
                />
              ) : null}
              {!cancelled ? <Badge label={relativeStart(event.startsAt, event.endsAt)} /> : null}
            </View>
            {!cancelled ? <SeatBar seats={event.seats} showArrived={showRole} /> : null}
          </View>
        </View>
      </Pressable>
    </Link>
  );
}

const styles = StyleSheet.create({
  inner: { flexDirection: 'row', gap: space.md },
  card: {
    backgroundColor: colors.surface,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.border,
    padding: space.md,
  },
  date: {
    width: 58,
    borderRadius: radius.md,
    backgroundColor: colors.primarySoft,
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: space.sm,
    alignSelf: 'flex-start',
  },
  month: { fontSize: 11, fontWeight: '800', color: colors.primaryDark, letterSpacing: 1 },
  day: { fontSize: 24, fontWeight: '800', color: colors.text, lineHeight: 28 },
  weekday: { fontSize: 11, fontWeight: '600', color: colors.textMuted },
  body: { flex: 1, gap: 6 },
  badges: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  struck: { textDecorationLine: 'line-through', color: colors.textMuted },
});
