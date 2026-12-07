import { router } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { ApiError } from '@/api/client';
import { findEventByCode, useDiscover } from '@/api/hooks';
import { useCurrentUser } from '@/auth/session';
import { EventCard } from '@/components/EventCard';
import { Screen } from '@/components/Screen';
import {
  Button,
  Card,
  EmptyState,
  ErrorState,
  Loading,
  SectionTitle,
  TextField,
} from '@/components/ui';
import { space } from '@/theme';

export default function DiscoverScreen() {
  const user = useCurrentUser();
  const events = useDiscover();
  const [code, setCode] = useState('');
  const [codeError, setCodeError] = useState<string | undefined>();
  const [looking, setLooking] = useState(false);

  async function openCode() {
    const cleaned = code.replace(/[^a-z0-9]/gi, '').toUpperCase();
    if (cleaned.length < 6) {
      setCodeError('Invite codes are 8 letters and numbers.');
      return;
    }
    setCodeError(undefined);
    setLooking(true);
    try {
      const event = await findEventByCode(cleaned);
      setCode('');
      router.push({ pathname: '/event/[id]', params: { id: event.id, code: cleaned } });
    } catch (e) {
      setCodeError(
        e instanceof ApiError && e.status === 404
          ? 'No event uses that code.'
          : 'Could not look that up.',
      );
    } finally {
      setLooking(false);
    }
  }

  return (
    <Screen
      title={`Hi, ${user.displayName.split(' ')[0]}`}
      subtitle="What's happening around you"
      refreshing={events.isRefetching}
      onRefresh={() => void events.refetch()}
    >
      <Card style={{ gap: space.sm }}>
        <View style={styles.codeRow}>
          <View style={{ flex: 1 }}>
            <TextField
              label="Got an invite code?"
              value={code}
              onChangeText={setCode}
              autoCapitalize="characters"
              placeholder="e.g. DESAAGM7"
              error={codeError}
              onSubmitEditing={openCode}
              testID="invite-code"
            />
          </View>
          <Button
            title="Open"
            onPress={openCode}
            loading={looking}
            style={styles.open}
            testID="open-code"
          />
        </View>
      </Card>

      <SectionTitle>Upcoming</SectionTitle>
      {events.isPending ? (
        <Loading />
      ) : events.isError ? (
        <ErrorState message={events.error.message} onRetry={() => void events.refetch()} />
      ) : events.data.length === 0 ? (
        <EmptyState
          icon="calendar-outline"
          title="Nothing on yet"
          message="Public events from your neighbourhood will show up here. Why not host one?"
          action={
            <Button title="Host an event" icon="add" onPress={() => router.push('/event-new')} />
          }
        />
      ) : (
        events.data.map((event) => <EventCard key={event.id} event={event} />)
      )}
    </Screen>
  );
}

const styles = StyleSheet.create({
  codeRow: { flexDirection: 'row', alignItems: 'flex-end', gap: space.sm },
  open: { marginBottom: 0, minWidth: 84 },
});
