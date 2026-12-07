import { useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { ApiError } from '@/api/client';
import { useCheckIn, useEvent, useGuestList } from '@/api/hooks';
import type { Rsvp, RsvpStatus } from '@/api/types';
import { Screen } from '@/components/Screen';
import {
  Badge,
  Banner,
  Card,
  EmptyState,
  ErrorState,
  Loading,
  Segmented,
  TextField,
} from '@/components/ui';
import { spacedCode, statusLabel } from '@/lib/format';
import { colors, font, radius, space } from '@/theme';

const FILTERS: readonly { label: string; value: RsvpStatus | 'all' }[] = [
  { label: 'All', value: 'all' },
  { label: 'Going', value: 'going' },
  { label: 'Arrived', value: 'checked_in' },
  { label: 'Waitlist', value: 'waitlisted' },
];

const tones: Record<RsvpStatus, 'success' | 'primary' | 'warn' | 'danger'> = {
  going: 'success',
  checked_in: 'primary',
  waitlisted: 'warn',
  cancelled: 'danger',
};

export default function GuestsScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const [filter, setFilter] = useState<RsvpStatus | 'all'>('all');
  const [query, setQuery] = useState('');
  const event = useEvent(id);
  const list = useGuestList(id, filter === 'all' ? undefined : filter, query.trim() || undefined);
  const { checkIn, undo } = useCheckIn(id);
  const [error, setError] = useState<string | null>(null);

  async function toggle(rsvp: Rsvp) {
    setError(null);
    try {
      if (rsvp.status === 'checked_in') await undo.mutateAsync(rsvp.id);
      else await checkIn.mutateAsync({ rsvpId: rsvp.id });
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Could not update that guest.');
    }
  }

  const counts = list.data?.counts;
  return (
    <Screen edges={[]} refreshing={list.isRefetching} onRefresh={() => void list.refetch()}>
      {event.data ? <Text style={font.heading}>{event.data.title}</Text> : null}
      {counts ? (
        <Text style={font.small} testID="guest-counts">
          {counts.going + counts.checkedIn} parties with seats · {counts.arrivedPeople}/
          {counts.expectedPeople} people arrived · {counts.waitlisted} waiting
        </Text>
      ) : null}
      <TextField
        label="Search"
        value={query}
        onChangeText={setQuery}
        placeholder="Name, email or ticket code"
        autoCapitalize="none"
        testID="guest-search"
      />
      <Segmented options={FILTERS} value={filter} onChange={setFilter} />
      {error ? <Banner tone="danger" title={error} /> : null}
      {list.isPending ? (
        <Loading />
      ) : list.isError ? (
        <ErrorState message={list.error.message} onRetry={() => void list.refetch()} />
      ) : list.data.rsvps.length === 0 ? (
        <EmptyState icon="people-outline" title={query ? 'No matches' : 'No guests here yet'} />
      ) : (
        <Card style={{ padding: 0, gap: 0 }}>
          {list.data.rsvps.map((r, i) => (
            <View key={r.id} style={[styles.row, i > 0 && styles.divider]}>
              <View style={{ flex: 1, gap: 2 }}>
                <Text style={font.body} numberOfLines={1}>
                  <Text style={{ fontWeight: '700' }}>{r.user.displayName}</Text>
                  {r.plusOnes > 0 ? <Text style={font.small}> +{r.plusOnes}</Text> : null}
                </Text>
                <View style={styles.meta}>
                  <Badge
                    label={
                      r.status === 'waitlisted' && r.waitlistPosition
                        ? `Waitlist #${r.waitlistPosition}`
                        : statusLabel[r.status]
                    }
                    tone={tones[r.status]}
                  />
                  {r.ticketCode ? (
                    <Text style={styles.code}>{spacedCode(r.ticketCode)}</Text>
                  ) : null}
                </View>
                {r.note ? (
                  <Text style={font.small} numberOfLines={2}>
                    “{r.note}”
                  </Text>
                ) : null}
              </View>
              {r.status === 'going' || r.status === 'checked_in' ? (
                <Pressable
                  accessibilityRole="button"
                  accessibilityLabel={
                    r.status === 'checked_in'
                      ? `Undo check-in for ${r.user.displayName}`
                      : `Check in ${r.user.displayName}`
                  }
                  onPress={() => void toggle(r)}
                  style={[styles.action, r.status === 'checked_in' && styles.actionDone]}
                >
                  <Text
                    style={[
                      styles.actionText,
                      r.status === 'checked_in' && { color: colors.success },
                    ]}
                  >
                    {r.status === 'checked_in' ? 'Undo' : 'Check in'}
                  </Text>
                </Pressable>
              ) : null}
            </View>
          ))}
        </Card>
      )}
    </Screen>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: space.md, padding: space.md },
  divider: { borderTopWidth: 1, borderTopColor: colors.border },
  meta: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  code: { fontSize: 12, fontWeight: '700', letterSpacing: 1, color: colors.textMuted },
  action: {
    paddingHorizontal: space.md,
    paddingVertical: space.sm,
    borderRadius: radius.pill,
    backgroundColor: colors.primary,
  },
  actionDone: { backgroundColor: colors.successSoft },
  actionText: { color: colors.onPrimary, fontWeight: '700' },
});
