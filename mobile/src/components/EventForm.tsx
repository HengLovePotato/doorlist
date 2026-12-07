import { useState } from 'react';
import { Text, View } from 'react-native';
import { ApiError } from '@/api/client';
import type { EventInput } from '@/api/types';
import { zoneLabel } from '@/lib/format';
import {
  DEADLINES,
  deviceTimeZone,
  validateEventForm,
  type Errors,
  type EventFormField,
  type EventFormValues,
} from '@/lib/validation';
import { colors, font, space } from '@/theme';
import { Banner, Button, Card, Segmented, Stepper, TextField } from './ui';

/** API field names → form fields, so server-side errors land under the right input. */
const SERVER_FIELDS: Record<string, EventFormField> = {
  title: 'title',
  description: 'description',
  venue: 'venue',
  startsAt: 'startTime',
  endsAt: 'endTime',
  capacity: 'capacity',
  maxPlusOnes: 'maxPlusOnes',
  rsvpDeadline: 'deadlineHours',
  visibility: 'visibility',
};

export function EventForm({
  initial,
  submitLabel,
  requireFuture = true,
  onSubmit,
}: {
  initial: EventFormValues;
  submitLabel: string;
  requireFuture?: boolean;
  onSubmit: (input: EventInput) => Promise<unknown>;
}) {
  const [values, setValues] = useState(initial);
  const [errors, setErrors] = useState<Errors<EventFormField>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const set = <K extends EventFormField>(key: K, value: EventFormValues[K]) =>
    setValues((v) => ({ ...v, [key]: value }));

  async function submit() {
    const result = validateEventForm(values, { requireFuture });
    setErrors(result.errors);
    setFormError(null);
    if (!result.input) return;
    setSaving(true);
    try {
      await onSubmit(result.input);
    } catch (e) {
      if (e instanceof ApiError) {
        const mapped: Errors<EventFormField> = {};
        for (const [field, messages] of Object.entries(e.fields)) {
          const target = SERVER_FIELDS[field];
          if (target && messages[0]) mapped[target] = messages[0];
        }
        setErrors(mapped);
        setFormError(Object.keys(mapped).length ? null : e.message);
      } else {
        setFormError('Something went wrong. Please try again.');
      }
    } finally {
      setSaving(false);
    }
  }

  return (
    <View style={{ gap: space.md }}>
      {formError ? <Banner tone="danger" icon="alert-circle-outline" title={formError} /> : null}
      <Card style={{ gap: space.md }}>
        <TextField
          label="Title"
          value={values.title}
          onChangeText={(t) => set('title', t)}
          placeholder="Rooftop film night"
          error={errors.title}
          maxLength={100}
          testID="event-title"
        />
        <TextField
          label="Where"
          value={values.venue}
          onChangeText={(t) => set('venue', t)}
          placeholder="Address or meeting point"
          error={errors.venue}
          maxLength={160}
          testID="event-venue"
        />
        <TextField
          label="Details"
          value={values.description}
          onChangeText={(t) => set('description', t)}
          placeholder="What to bring, parking, who it's for…"
          multiline
          error={errors.description}
          maxLength={2000}
        />
      </Card>

      <Card style={{ gap: space.md }}>
        <TextField
          label="Date"
          value={values.date}
          onChangeText={(t) => set('date', t)}
          placeholder="YYYY-MM-DD"
          error={errors.date}
          autoCapitalize="none"
          testID="event-date"
        />
        <View style={{ flexDirection: 'row', gap: space.md }}>
          <View style={{ flex: 1 }}>
            <TextField
              label="Starts"
              value={values.startTime}
              onChangeText={(t) => set('startTime', t)}
              placeholder="19:00"
              error={errors.startTime}
              testID="event-start"
            />
          </View>
          <View style={{ flex: 1 }}>
            <TextField
              label="Ends"
              value={values.endTime}
              onChangeText={(t) => set('endTime', t)}
              placeholder="22:00"
              error={errors.endTime}
              testID="event-end"
            />
          </View>
        </View>
        <Text style={font.small}>
          Times are in {zoneLabel(deviceTimeZone())}. An end time before the start means the next
          day.
        </Text>
        <Segmented
          label="Close RSVPs (before the start)"
          options={DEADLINES.map((d) => ({ label: d.label, value: d.hours }))}
          value={values.deadlineHours}
          onChange={(h) => set('deadlineHours', h)}
        />
        {errors.deadlineHours ? (
          <Text style={{ color: colors.danger, fontSize: 13 }}>{errors.deadlineHours}</Text>
        ) : null}
      </Card>

      <Card style={{ gap: space.md }}>
        <TextField
          label="Capacity (people, including plus-ones)"
          value={values.capacity}
          onChangeText={(t) => set('capacity', t.replace(/[^0-9]/g, ''))}
          keyboardType="number-pad"
          error={errors.capacity}
          testID="event-capacity"
        />
        <Stepper
          label="Plus-ones per guest"
          value={values.maxPlusOnes}
          max={5}
          onChange={(n) => set('maxPlusOnes', n)}
        />
        <Segmented
          label="Who can find it"
          options={[
            { label: 'Public', value: 'public' },
            { label: 'Invite code only', value: 'unlisted' },
          ]}
          value={values.visibility}
          onChange={(v) => set('visibility', v)}
        />
      </Card>

      <Button title={submitLabel} onPress={submit} loading={saving} testID="event-submit" />
    </View>
  );
}
