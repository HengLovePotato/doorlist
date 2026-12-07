import { Link, router } from 'expo-router';
import { useState } from 'react';
import { Pressable } from 'react-native';
import { useTickets } from '@/api/hooks';
import { Screen } from '@/components/Screen';
import { TicketStub } from '@/components/TicketStub';
import { Button, EmptyState, ErrorState, Loading, Segmented } from '@/components/ui';

export default function TicketsScreen() {
  const [scope, setScope] = useState<'upcoming' | 'past'>('upcoming');
  const tickets = useTickets(scope);

  return (
    <Screen
      title="Your tickets"
      subtitle="Show the code at the door"
      refreshing={tickets.isRefetching}
      onRefresh={() => void tickets.refetch()}
    >
      <Segmented
        options={[
          { label: 'Upcoming', value: 'upcoming' },
          { label: 'Past', value: 'past' },
        ]}
        value={scope}
        onChange={setScope}
      />
      {tickets.isPending ? (
        <Loading />
      ) : tickets.isError ? (
        <ErrorState message={tickets.error.message} onRetry={() => void tickets.refetch()} />
      ) : tickets.data.length === 0 ? (
        <EmptyState
          icon="ticket-outline"
          title={scope === 'upcoming' ? 'No tickets yet' : 'No past events'}
          message={
            scope === 'upcoming' ? 'RSVP to an event and your ticket appears here.' : undefined
          }
          action={
            scope === 'upcoming' ? (
              <Button
                title="Find something to do"
                variant="secondary"
                onPress={() => router.push('/discover')}
              />
            ) : undefined
          }
        />
      ) : (
        tickets.data.map((t) => (
          <Link key={t.id} href={`/event/${t.event.id}`} asChild>
            <Pressable accessibilityRole="link" accessibilityLabel={`Ticket for ${t.event.title}`}>
              <TicketStub
                rsvp={t}
                title={t.event.title}
                venue={t.event.venue}
                startsAt={t.event.startsAt}
                endsAt={t.event.endsAt}
                timezone={t.event.timezone}
              />
            </Pressable>
          </Link>
        ))
      )}
    </Screen>
  );
}
