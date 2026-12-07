import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { useEvent, useUpdateEvent } from '@/api/hooks';
import { EventForm } from '@/components/EventForm';
import { Screen } from '@/components/Screen';
import { Banner, ErrorState, Loading } from '@/components/ui';
import { formValuesFromEvent } from '@/lib/validation';

export default function EditEventScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const event = useEvent(id);
  const update = useUpdateEvent(id);
  const [promoted, setPromoted] = useState<number | null>(null);

  if (event.isPending) return <Loading />;
  if (event.isError) return <ErrorState message={event.error.message} />;

  return (
    <Screen edges={['bottom']}>
      {promoted ? (
        <Banner
          tone="success"
          title={`${promoted} waitlisted ${promoted === 1 ? 'party' : 'parties'} got a spot`}
        />
      ) : null}
      <EventForm
        initial={formValuesFromEvent(event.data)}
        submitLabel="Save changes"
        requireFuture={false}
        onSubmit={async (input) => {
          const saved = await update.mutateAsync(input);
          if (saved.promoted) setPromoted(saved.promoted);
          else router.back();
        }}
      />
    </Screen>
  );
}
