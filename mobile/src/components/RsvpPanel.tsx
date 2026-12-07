import { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { ApiError } from '@/api/client';
import { useRsvpActions } from '@/api/hooks';
import type { EventDetail, Rsvp } from '@/api/types';
import { ordinal, partyLabel } from '@/lib/format';
import { colors, font, space } from '@/theme';
import { TicketStub } from './TicketStub';
import { Banner, Button, Card, Stepper, TextField } from './ui';

type Feedback = {
  tone: 'success' | 'warn' | 'danger' | 'neutral';
  title: string;
  message?: string;
};

function feedbackFor(rsvp: Rsvp): Feedback {
  if (rsvp.status === 'waitlisted') {
    return {
      tone: 'warn',
      title: `You're on the waitlist (${ordinal(rsvp.waitlistPosition ?? 1)} in line)`,
      message: 'We move people up automatically, first come first served, when a spot opens.',
    };
  }
  return {
    tone: 'success',
    title: "You're in! See you there.",
    message: 'Your ticket code is below.',
  };
}

/** RSVP, change your party, or cancel — everything a guest does on the event page. */
export function RsvpPanel({ event, inviteCode }: { event: EventDetail; inviteCode?: string }) {
  const { create, update, cancel } = useRsvpActions(event.id);
  const mine = event.myRsvp;
  const active = mine && mine.status !== 'cancelled' ? mine : null;
  const [plusOnes, setPlusOnes] = useState(active?.plusOnes ?? 0);
  const [note, setNote] = useState('');
  const [feedback, setFeedback] = useState<Feedback | null>(null);
  const [confirmCancel, setConfirmCancel] = useState(false);

  const fail = (e: unknown) =>
    setFeedback({
      tone: 'danger',
      title: e instanceof ApiError ? e.message : 'Something went wrong.',
    });

  async function rsvpNow() {
    setFeedback(null);
    try {
      const rsvp = await create.mutateAsync({ plusOnes, note, inviteCode });
      setFeedback(feedbackFor(rsvp));
    } catch (e) {
      fail(e);
    }
  }

  async function saveParty() {
    setFeedback(null);
    try {
      const rsvp = await update.mutateAsync({ plusOnes });
      setFeedback({
        tone: 'success',
        title: `Updated: ${partyLabel(rsvp.partySize).toLowerCase()}`,
      });
    } catch (e) {
      fail(e);
    }
  }

  async function cancelNow() {
    if (!confirmCancel) {
      setConfirmCancel(true);
      return;
    }
    setConfirmCancel(false);
    setFeedback(null);
    try {
      await cancel.mutateAsync();
      setPlusOnes(0);
      setFeedback({
        tone: 'neutral',
        title: 'Your RSVP is cancelled',
        message: 'Your spot went to the next person in line.',
      });
    } catch (e) {
      fail(e);
    }
  }

  const banner = feedback ? (
    <Banner
      tone={feedback.tone}
      title={feedback.title}
      message={feedback.message}
      testID="rsvp-feedback"
    />
  ) : null;

  if (event.status === 'cancelled') {
    return (
      <Banner
        tone="danger"
        icon="close-circle-outline"
        title="This event was cancelled"
        message="The host called it off. Any RSVPs were cancelled."
      />
    );
  }

  if (active) {
    const canGrow = event.rsvpOpen;
    const changed = plusOnes !== active.plusOnes;
    return (
      <View style={{ gap: space.md }}>
        {banner}
        <TicketStub
          testID="my-ticket"
          rsvp={active}
          title={event.title}
          venue={event.venue}
          startsAt={event.startsAt}
          endsAt={event.endsAt}
          timezone={event.timezone}
        />
        {active.status !== 'checked_in' ? (
          <Card style={{ gap: space.md }}>
            {event.maxPlusOnes > 0 ? (
              <>
                <Stepper
                  label="Plus-ones"
                  value={plusOnes}
                  max={canGrow ? event.maxPlusOnes : active.plusOnes}
                  onChange={setPlusOnes}
                />
                {changed ? (
                  <Button
                    title="Save party size"
                    onPress={saveParty}
                    loading={update.isPending}
                    variant="secondary"
                  />
                ) : null}
              </>
            ) : null}
            <Button
              title={confirmCancel ? 'Tap again to cancel your RSVP' : "Can't make it"}
              variant="danger"
              icon="close-outline"
              onPress={cancelNow}
              loading={cancel.isPending}
              testID="cancel-rsvp"
            />
          </Card>
        ) : (
          <Text style={[font.small, { textAlign: 'center' }]}>You’re checked in. Enjoy!</Text>
        )}
      </View>
    );
  }

  if (!event.rsvpOpen) {
    return (
      <View style={{ gap: space.md }}>
        {banner}
        <Banner tone="neutral" icon="lock-closed-outline" title="RSVPs are closed" />
      </View>
    );
  }

  const party = plusOnes + 1;
  const fits = party <= event.seats.available;
  return (
    <View style={{ gap: space.md }}>
      {banner}
      <Card style={{ gap: space.md }}>
        <Text style={font.heading}>Are you going?</Text>
        {event.maxPlusOnes > 0 ? (
          <Stepper
            label="Plus-ones"
            value={plusOnes}
            max={event.maxPlusOnes}
            onChange={setPlusOnes}
          />
        ) : null}
        <TextField
          label="Note for the host (optional)"
          value={note}
          onChangeText={setNote}
          placeholder="Dietary needs, arriving late…"
          maxLength={280}
        />
        {!fits ? (
          <Text style={[font.small, styles.warn]}>
            {event.seats.available === 0
              ? "It's full right now — you'll join the waitlist and move up automatically."
              : `Only ${event.seats.available} left — not enough for ${party}, so you'll join the waitlist.`}
          </Text>
        ) : null}
        <Button
          title={fits ? "RSVP — I'm going" : 'Join the waitlist'}
          icon={fits ? 'checkmark-circle-outline' : 'time-outline'}
          onPress={rsvpNow}
          loading={create.isPending}
          testID="rsvp"
        />
      </Card>
    </View>
  );
}

const styles = StyleSheet.create({
  warn: { color: colors.warn },
});
