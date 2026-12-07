import { router } from 'expo-router';
import { useHosting } from '@/api/hooks';
import { EventCard } from '@/components/EventCard';
import { Screen } from '@/components/Screen';
import { Button, EmptyState, ErrorState, Loading } from '@/components/ui';

export default function HostingScreen() {
  const events = useHosting();
  return (
    <Screen
      title="Hosting"
      subtitle="Events you run or help at"
      refreshing={events.isRefetching}
      onRefresh={() => void events.refetch()}
      headerRight={
        <Button
          title="New"
          icon="add"
          onPress={() => router.push('/event-new')}
          testID="new-event"
        />
      }
    >
      {events.isPending ? (
        <Loading />
      ) : events.isError ? (
        <ErrorState message={events.error.message} onRetry={() => void events.refetch()} />
      ) : events.data.length === 0 ? (
        <EmptyState
          icon="megaphone-outline"
          title="You're not hosting anything"
          message="Create an event, share the invite code, and run the door from your phone."
          action={
            <Button title="Create an event" icon="add" onPress={() => router.push('/event-new')} />
          }
        />
      ) : (
        events.data.map((event) => <EventCard key={event.id} event={event} showRole />)
      )}
    </Screen>
  );
}
