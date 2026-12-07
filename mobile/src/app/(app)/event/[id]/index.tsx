import Ionicons from '@expo/vector-icons/Ionicons';
import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { Share, StyleSheet, Text, View } from 'react-native';
import { ApiError } from '@/api/client';
import { useCancelEvent, useEvent } from '@/api/hooks';
import { RsvpPanel } from '@/components/RsvpPanel';
import { Screen } from '@/components/Screen';
import { SeatBar } from '@/components/SeatBar';
import { Badge, Banner, Button, Card, ErrorState, Loading, SectionTitle } from '@/components/ui';
import { formatDay, formatTime, formatWhen, relativeStart, zoneLabel } from '@/lib/format';
import { colors, font, radius, space } from '@/theme';

const roleLabel = {
  host: "You're hosting",
  cohost: "You're a co-host",
  door: "You're on the door",
} as const;

export default function EventScreen() {
  const { id, code } = useLocalSearchParams<{ id: string; code?: string }>();
  const event = useEvent(id, code);
  const cancelEvent = useCancelEvent(id);
  const [confirmCancel, setConfirmCancel] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (event.isPending) return <Loading />;
  if (event.isError) {
    const notFound = event.error instanceof ApiError && event.error.status === 404;
    return (
      <ErrorState
        message={notFound ? "This event doesn't exist or is invite-only." : event.error.message}
        onRetry={notFound ? undefined : () => void event.refetch()}
      />
    );
  }
  const e = event.data;
  const role = e.myRole;
  const canEdit = role === 'host' || role === 'cohost';
  const live = e.status === 'published';

  async function cancelTheEvent() {
    if (!confirmCancel) {
      setConfirmCancel(true);
      return;
    }
    setError(null);
    try {
      await cancelEvent.mutateAsync();
      setConfirmCancel(false);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not cancel the event.');
    }
  }

  return (
    <Screen edges={[]} refreshing={event.isRefetching} onRefresh={() => void event.refetch()}>
      <View style={{ gap: space.sm }}>
        <View style={styles.badges}>
          {role ? <Badge label={roleLabel[role]} tone="primary" icon="star-outline" /> : null}
          {e.visibility === 'unlisted' ? (
            <Badge label="Invite only" icon="lock-closed-outline" />
          ) : null}
          {live ? (
            <Badge label={relativeStart(e.startsAt, e.endsAt)} />
          ) : (
            <Badge label="Cancelled" tone="danger" />
          )}
        </View>
        <Text style={font.title} accessibilityRole="header">
          {e.title}
        </Text>
        <Text style={font.small}>Hosted by {e.host.displayName}</Text>
      </View>

      <Card style={{ gap: space.md }}>
        <Row
          icon="calendar-outline"
          text={formatWhen(e.startsAt, e.endsAt, e.timezone)}
          sub={zoneLabel(e.timezone)}
        />
        <Row icon="location-outline" text={e.venue} />
        {e.rsvpDeadline && live ? (
          <Row
            icon="hourglass-outline"
            text={`RSVP by ${formatDay(e.rsvpDeadline, e.timezone)}, ${formatTime(e.rsvpDeadline, e.timezone)}`}
          />
        ) : null}
        <Row
          icon="people-outline"
          text={
            e.maxPlusOnes > 0
              ? `Up to ${e.maxPlusOnes} plus-one${e.maxPlusOnes > 1 ? 's' : ''} each`
              : 'No plus-ones'
          }
        />
        {live ? <SeatBar seats={e.seats} showArrived={!!role} /> : null}
      </Card>

      {e.description ? (
        <Card>
          <Text style={font.body}>{e.description}</Text>
        </Card>
      ) : null}

      {role ? (
        <>
          <SectionTitle>Run the event</SectionTitle>
          {error ? <Banner tone="danger" title={error} /> : null}
          {e.inviteCode ? (
            <Card style={styles.codeCard}>
              <View style={{ flex: 1 }}>
                <Text style={font.label}>INVITE CODE</Text>
                <Text style={styles.invite} selectable testID="invite-code-value">
                  {e.inviteCode}
                </Text>
              </View>
              <Button
                title="Share"
                variant="secondary"
                icon="share-outline"
                onPress={() =>
                  void Share.share({
                    message: `You're invited to ${e.title}! Open Doorlist and enter code ${e.inviteCode}.`,
                  }).catch(() => undefined)
                }
              />
            </Card>
          ) : null}
          {live ? (
            <Button
              title="Door check-in"
              icon="scan-outline"
              onPress={() => router.push(`/event/${e.id}/door`)}
              testID="open-door"
            />
          ) : null}
          <View style={styles.grid}>
            <Button
              title="Guest list"
              variant="secondary"
              icon="list-outline"
              style={styles.half}
              onPress={() => router.push(`/event/${e.id}/guests`)}
              testID="open-guests"
            />
            <Button
              title="Team"
              variant="secondary"
              icon="people-circle-outline"
              style={styles.half}
              onPress={() => router.push(`/event/${e.id}/team`)}
            />
          </View>
          {canEdit && live ? (
            <Button
              title="Edit details"
              variant="secondary"
              icon="create-outline"
              onPress={() => router.push(`/event/${e.id}/edit`)}
            />
          ) : null}
          {role === 'host' && live ? (
            <Button
              title={confirmCancel ? 'Tap again to cancel for everyone' : 'Cancel event'}
              variant="danger"
              icon="trash-outline"
              onPress={cancelTheEvent}
              loading={cancelEvent.isPending}
            />
          ) : null}
        </>
      ) : null}

      {role ? <SectionTitle>Your RSVP</SectionTitle> : null}
      <RsvpPanel event={e} inviteCode={code} />
    </Screen>
  );
}

function Row({
  icon,
  text,
  sub,
}: {
  icon: 'calendar-outline' | 'location-outline' | 'hourglass-outline' | 'people-outline';
  text: string;
  sub?: string;
}) {
  return (
    <View style={styles.row}>
      <View style={styles.rowIcon}>
        <Ionicons name={icon} size={18} color={colors.primaryDark} />
      </View>
      <View style={{ flex: 1 }}>
        <Text style={font.body}>{text}</Text>
        {sub ? <Text style={font.small}>{sub}</Text> : null}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  badges: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  row: { flexDirection: 'row', gap: space.md, alignItems: 'center' },
  rowIcon: {
    width: 34,
    height: 34,
    borderRadius: radius.sm,
    backgroundColor: colors.primarySoft,
    alignItems: 'center',
    justifyContent: 'center',
  },
  codeCard: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  invite: { fontSize: 22, fontWeight: '800', letterSpacing: 3, color: colors.text },
  grid: { flexDirection: 'row', gap: space.md },
  half: { flex: 1 },
});
