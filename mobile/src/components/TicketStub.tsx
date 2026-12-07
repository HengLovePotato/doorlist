import { StyleSheet, Text, View } from 'react-native';
import type { Rsvp, RsvpStatus } from '@/api/types';
import { formatWhen, ordinal, partyLabel, spacedCode, statusLabel } from '@/lib/format';
import { colors, font, radius, space } from '@/theme';
import { Badge } from './ui';

const tone: Record<RsvpStatus, 'success' | 'warn' | 'danger' | 'primary'> = {
  going: 'success',
  checked_in: 'primary',
  waitlisted: 'warn',
  cancelled: 'danger',
};

/** A paper ticket: event on top, the code to show at the door below the perforation. */
export function TicketStub({
  rsvp,
  title,
  venue,
  startsAt,
  endsAt,
  timezone,
  testID,
}: {
  rsvp: Rsvp;
  title: string;
  venue: string;
  startsAt: string;
  endsAt: string;
  timezone: string;
  testID?: string;
}) {
  const waiting = rsvp.status === 'waitlisted';
  const muted = rsvp.status === 'cancelled';
  return (
    <View testID={testID} style={[styles.ticket, muted && { opacity: 0.6 }]}>
      <View style={styles.top}>
        <View style={styles.rowBetween}>
          <Badge
            label={
              waiting && rsvp.waitlistPosition
                ? `${ordinal(rsvp.waitlistPosition)} in line`
                : statusLabel[rsvp.status]
            }
            tone={tone[rsvp.status]}
          />
          <Text style={font.small}>{partyLabel(rsvp.partySize)}</Text>
        </View>
        <Text style={font.heading} numberOfLines={2}>
          {title}
        </Text>
        <Text style={font.small}>{formatWhen(startsAt, endsAt, timezone)}</Text>
        <Text style={font.small} numberOfLines={1}>
          {venue}
        </Text>
      </View>
      <View style={styles.perforation}>
        <View style={[styles.notch, styles.notchLeft]} />
        <View style={styles.dashes} />
        <View style={[styles.notch, styles.notchRight]} />
      </View>
      <View style={styles.bottom}>
        <Text style={font.label}>
          {waiting ? 'TICKET (ACTIVE ONCE YOU GET A SPOT)' : 'SHOW THIS AT THE DOOR'}
        </Text>
        <Text
          style={[font.code, waiting && { color: colors.textMuted }]}
          accessibilityLabel={`Ticket code ${rsvp.ticketCode?.split('').join(' ')}`}
          selectable
        >
          {rsvp.ticketCode ? spacedCode(rsvp.ticketCode) : '—'}
        </Text>
      </View>
    </View>
  );
}

const NOTCH = 18;

const styles = StyleSheet.create({
  ticket: {
    backgroundColor: colors.surface,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.border,
    overflow: 'hidden',
  },
  top: { padding: space.lg, gap: 6 },
  rowBetween: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  perforation: { height: NOTCH, justifyContent: 'center' },
  dashes: {
    marginHorizontal: NOTCH,
    borderTopWidth: 2,
    borderStyle: 'dashed',
    borderColor: colors.border,
  },
  notch: {
    position: 'absolute',
    width: NOTCH,
    height: NOTCH,
    borderRadius: NOTCH / 2,
    backgroundColor: colors.bg,
    borderWidth: 1,
    borderColor: colors.border,
  },
  notchLeft: { left: -NOTCH / 2 },
  notchRight: { right: -NOTCH / 2 },
  bottom: {
    padding: space.lg,
    paddingTop: space.sm,
    gap: 4,
    alignItems: 'center',
    backgroundColor: colors.surfaceAlt,
  },
});
