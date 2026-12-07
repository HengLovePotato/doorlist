import { router } from 'expo-router';
import { useCreateEvent } from '@/api/hooks';
import { EventForm } from '@/components/EventForm';
import { Screen } from '@/components/Screen';
import { emptyEventForm } from '@/lib/validation';

export default function NewEventScreen() {
  const create = useCreateEvent();
  return (
    <Screen edges={['bottom']}>
      <EventForm
        initial={emptyEventForm()}
        submitLabel="Create event"
        onSubmit={async (input) => {
          const event = await create.mutateAsync(input);
          router.replace(`/event/${event.id}`);
        }}
      />
    </Screen>
  );
}
