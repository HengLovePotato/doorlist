import { useState } from 'react';
import { StyleSheet, Text, TextInput, View } from 'react-native';
import { ApiError } from '@/api/client';
import { useCheckIn } from '@/api/hooks';
import type { Rsvp } from '@/api/types';
import { formatTime, partyLabel, statusLabel } from '@/lib/format';
import { colors, font, radius, space } from '@/theme';
import { Banner, Button, Card } from './ui';

type Result =
  | { kind: 'ok'; rsvp: Rsvp }
  | { kind: 'error'; tone: 'warn' | 'danger' | 'neutral'; title: string; message?: string };

export function describeCheckInError(
  error: unknown,
  timeZone?: string,
): Extract<Result, { kind: 'error' }> {
  if (!(error instanceof ApiError))
    return { kind: 'error', tone: 'danger', title: 'Something went wrong.' };
  const d = error.details;
  switch (error.code) {
    case 'already_checked_in':
      return {
        kind: 'error',
        tone: 'warn',
        title: `${String(d.guest ?? 'This guest')} is already in`,
        message:
          typeof d.checkedInAt === 'string'
            ? `Checked in at ${formatTime(d.checkedInAt, timeZone)}.`
            : undefined,
      };
    case 'not_on_list':
      return {
        kind: 'error',
        tone: 'danger',
        title: `${String(d.guest ?? 'This guest')} isn't on the list`,
        message: `Their RSVP is ${statusLabel[d.status as Rsvp['status']]?.toLowerCase() ?? String(d.status)}.`,
      };
    case 'ticket_not_found':
      return {
        kind: 'error',
        tone: 'danger',
        title: 'No ticket with that code',
        message: 'Check the code, or search the guest list by name.',
      };
    case 'check_in_not_open':
      return {
        kind: 'error',
        tone: 'neutral',
        title: 'Check-in is not open yet',
        message:
          typeof d.opensAt === 'string'
            ? `It opens at ${formatTime(d.opensAt, timeZone)}.`
            : error.message,
      };
    default:
      return { kind: 'error', tone: 'danger', title: error.message };
  }
}

/** Type (or paste) a ticket code and check the guest in. */
export function DoorCheckIn({ eventId, timeZone }: { eventId: string; timeZone?: string }) {
  const { checkIn, undo } = useCheckIn(eventId);
  const [code, setCode] = useState('');
  const [result, setResult] = useState<Result | null>(null);

  async function submit() {
    const cleaned = code.replace(/[^a-z0-9]/gi, '').toUpperCase();
    if (!cleaned) return;
    try {
      const rsvp = await checkIn.mutateAsync({ ticketCode: cleaned });
      setResult({ kind: 'ok', rsvp });
      setCode('');
    } catch (e) {
      setResult(describeCheckInError(e, timeZone));
    }
  }

  async function undoLast() {
    if (result?.kind !== 'ok') return;
    try {
      await undo.mutateAsync(result.rsvp.id);
      setResult({
        kind: 'error',
        tone: 'neutral',
        title: `Undid check-in for ${result.rsvp.user.displayName}`,
      });
    } catch (e) {
      setResult(describeCheckInError(e, timeZone));
    }
  }

  return (
    <View style={{ gap: space.md }}>
      <Card style={{ gap: space.md }}>
        <Text style={font.label}>TICKET CODE</Text>
        <TextInput
          testID="ticket-code"
          accessibilityLabel="Ticket code"
          value={code}
          onChangeText={(t) => setCode(t.toUpperCase())}
          onSubmitEditing={submit}
          autoCapitalize="characters"
          autoCorrect={false}
          placeholder="K7Q-2M9"
          placeholderTextColor={colors.border}
          maxLength={9}
          style={styles.codeInput}
        />
        <Button
          title="Check in"
          icon="checkmark-done-outline"
          onPress={submit}
          loading={checkIn.isPending}
          testID="check-in"
        />
      </Card>
      {result?.kind === 'ok' ? (
        <View style={{ gap: space.sm }}>
          <Banner
            testID="check-in-result"
            tone="success"
            icon="checkmark-circle"
            title={`${result.rsvp.user.displayName} is in`}
            message={`${partyLabel(result.rsvp.partySize).replace('You', 'Guest')}${result.rsvp.note ? ` · “${result.rsvp.note}”` : ''}`}
          />
          <Button
            title="Undo"
            variant="ghost"
            icon="arrow-undo-outline"
            onPress={undoLast}
            loading={undo.isPending}
          />
        </View>
      ) : result ? (
        <Banner
          testID="check-in-result"
          tone={result.tone}
          icon="alert-circle-outline"
          title={result.title}
          message={result.message}
        />
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  codeInput: {
    fontSize: 32,
    fontWeight: '800',
    letterSpacing: 6,
    textAlign: 'center',
    color: colors.text,
    borderWidth: 2,
    borderColor: colors.border,
    borderRadius: radius.md,
    paddingVertical: space.md,
    backgroundColor: colors.surfaceAlt,
  },
});
