import { router, useLocalSearchParams } from 'expo-router';
import { StyleSheet, Text, View } from 'react-native';
import { useEvent, useGuestList } from '@/api/hooks';
import { DoorCheckIn } from '@/components/DoorCheckIn';
import { Screen } from '@/components/Screen';
import { Button, Card, ErrorState, Loading } from '@/components/ui';
import { formatTime } from '@/lib/format';
import { colors, font, space } from '@/theme';

export default function DoorScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const event = useEvent(id);
  const guests = useGuestList(id);

  if (event.isPending) return <Loading />;
  if (event.isError)
    return <ErrorState message={event.error.message} onRetry={() => void event.refetch()} />;
  const e = event.data;
  const counts = guests.data?.counts;
  const opensAt = new Date(e.checkInWindow.opensAt);

  return (
    <Screen edges={[]} refreshing={guests.isRefetching} onRefresh={() => void guests.refetch()}>
      <Text style={font.heading}>{e.title}</Text>
      <View style={styles.stats}>
        <Stat
          label="Arrived"
          value={counts ? `${counts.arrivedPeople}` : '–'}
          sub={counts ? `of ${counts.expectedPeople} expected` : ''}
          tone={colors.success}
        />
        <Stat
          label="Still to come"
          value={counts ? `${counts.expectedPeople - counts.arrivedPeople}` : '–'}
          sub="people"
          tone={colors.primary}
        />
        <Stat
          label="Waitlist"
          value={counts ? `${counts.waitlisted}` : '–'}
          sub="parties"
          tone={colors.warn}
        />
      </View>
      {opensAt > new Date() ? (
        <Text style={font.small}>
          Check-in opens at {formatTime(e.checkInWindow.opensAt, e.timezone)}.
        </Text>
      ) : null}
      <DoorCheckIn eventId={id} timeZone={e.timezone} />
      <Button
        title="Search the guest list"
        variant="secondary"
        icon="search-outline"
        onPress={() => router.push(`/event/${id}/guests`)}
      />
    </Screen>
  );
}

function Stat({
  label,
  value,
  sub,
  tone,
}: {
  label: string;
  value: string;
  sub: string;
  tone: string;
}) {
  return (
    <Card style={styles.stat}>
      <Text style={font.label}>{label.toUpperCase()}</Text>
      <Text style={[styles.value, { color: tone }]}>{value}</Text>
      <Text style={font.small}>{sub}</Text>
    </Card>
  );
}

const styles = StyleSheet.create({
  stats: { flexDirection: 'row', gap: space.sm },
  stat: { flex: 1, padding: space.md, gap: 2 },
  value: { fontSize: 28, fontWeight: '800' },
});
