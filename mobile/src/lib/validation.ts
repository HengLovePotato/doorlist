import type { EventInput, Visibility } from '@/api/types';

export const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export type Errors<K extends string> = Partial<Record<K, string>>;

export function validateSignIn(email: string, password: string): Errors<'email' | 'password'> {
  const errors: Errors<'email' | 'password'> = {};
  if (!EMAIL_RE.test(email.trim())) errors.email = 'Enter a valid email address.';
  if (!password) errors.password = 'Enter your password.';
  return errors;
}

export function validateSignUp(
  name: string,
  email: string,
  password: string,
): Errors<'displayName' | 'email' | 'password'> {
  const errors: Errors<'displayName' | 'email' | 'password'> = {};
  if (!name.trim()) errors.displayName = 'Tell people who you are.';
  else if (name.trim().length > 60) errors.displayName = 'Keep it under 60 characters.';
  if (!EMAIL_RE.test(email.trim())) errors.email = 'Enter a valid email address.';
  if (password.length < 8) errors.password = 'Use at least 8 characters.';
  return errors;
}

/** How long before the start RSVPs close. */
export const DEADLINES = [
  { label: 'At start', hours: 0 },
  { label: '2 h', hours: 2 },
  { label: '1 day', hours: 24 },
  { label: '2 days', hours: 48 },
] as const;

export interface EventFormValues {
  title: string;
  description: string;
  venue: string;
  date: string; // YYYY-MM-DD, device local time
  startTime: string; // HH:MM
  endTime: string; // HH:MM; earlier than start means "next day"
  capacity: string;
  maxPlusOnes: number;
  deadlineHours: number;
  visibility: Visibility;
}

export type EventFormField = keyof EventFormValues;

const DATE_RE = /^(\d{4})-(\d{2})-(\d{2})$/;
const TIME_RE = /^([01]?\d|2[0-3]):([0-5]\d)$/;

function localDate(date: string, time: string): Date | null {
  const d = DATE_RE.exec(date.trim());
  const t = TIME_RE.exec(time.trim());
  if (!d || !t) return null;
  const [, y, m, day] = d.map(Number) as [number, number, number, number];
  const [, hh, mm] = t.map(Number) as [number, number, number];
  const value = new Date(y, m - 1, day, hh, mm);
  // Reject 2026-02-31 and friends, which Date would silently roll over.
  if (value.getFullYear() !== y || value.getMonth() !== m - 1 || value.getDate() !== day) {
    return null;
  }
  return value;
}

export function deviceTimeZone(): string {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC';
  } catch {
    return 'UTC';
  }
}

/** Validate the event form and build the API payload. */
export function validateEventForm(
  values: EventFormValues,
  { now = new Date(), requireFuture = true, timeZone = deviceTimeZone() } = {},
): { errors: Errors<EventFormField>; input?: EventInput } {
  const errors: Errors<EventFormField> = {};
  const title = values.title.trim();
  const venue = values.venue.trim();
  if (title.length < 3) errors.title = 'Give it a title (3+ characters).';
  if (title.length > 100) errors.title = 'Keep the title under 100 characters.';
  if (venue.length < 2) errors.venue = 'Where is it?';
  if (values.description.length > 2000) errors.description = 'Keep it under 2000 characters.';

  const capacity = Number(values.capacity);
  if (!Number.isInteger(capacity) || capacity < 1 || capacity > 10000) {
    errors.capacity = 'Capacity must be a whole number from 1 to 10,000.';
  }

  const start = localDate(values.date, values.startTime);
  let end = localDate(values.date, values.endTime);
  if (!localDate(values.date, '00:00')) errors.date = 'Use YYYY-MM-DD.';
  else if (!start) errors.startTime = 'Use 24-hour HH:MM.';
  if (!TIME_RE.test(values.endTime.trim())) errors.endTime = 'Use 24-hour HH:MM.';

  if (start && end) {
    if (end.getTime() === start.getTime()) errors.endTime = 'End must be after the start.';
    if (end < start) end = new Date(end.getTime() + 24 * 3600_000); // overnight
    if (end.getTime() - start.getTime() < 15 * 60_000 && !errors.endTime) {
      errors.endTime = 'Events last at least 15 minutes.';
    }
    if (requireFuture && start <= now) errors.startTime = 'Pick a time in the future.';
  }

  if (Object.keys(errors).length > 0 || !start || !end) return { errors };
  const deadline =
    values.deadlineHours > 0
      ? new Date(start.getTime() - values.deadlineHours * 3600_000).toISOString()
      : null;
  return {
    errors,
    input: {
      title,
      description: values.description.trim(),
      venue,
      startsAt: start.toISOString(),
      endsAt: end.toISOString(),
      timezone: timeZone,
      capacity,
      maxPlusOnes: values.maxPlusOnes,
      rsvpDeadline: deadline,
      visibility: values.visibility,
    },
  };
}

function pad(n: number) {
  return String(n).padStart(2, '0');
}

/** Pre-fill the form from an existing event (shown in device local time). */
export function formValuesFromEvent(event: {
  title: string;
  description: string;
  venue: string;
  startsAt: string;
  endsAt: string;
  capacity: number;
  maxPlusOnes: number;
  rsvpDeadline: string | null;
  visibility: Visibility;
}): EventFormValues {
  const start = new Date(event.startsAt);
  const end = new Date(event.endsAt);
  const hoursBefore = event.rsvpDeadline
    ? Math.round((start.getTime() - new Date(event.rsvpDeadline).getTime()) / 3600_000)
    : 0;
  const closest = DEADLINES.reduce((best, d) =>
    Math.abs(d.hours - hoursBefore) < Math.abs(best.hours - hoursBefore) ? d : best,
  );
  return {
    title: event.title,
    description: event.description,
    venue: event.venue,
    date: `${start.getFullYear()}-${pad(start.getMonth() + 1)}-${pad(start.getDate())}`,
    startTime: `${pad(start.getHours())}:${pad(start.getMinutes())}`,
    endTime: `${pad(end.getHours())}:${pad(end.getMinutes())}`,
    capacity: String(event.capacity),
    maxPlusOnes: event.maxPlusOnes,
    deadlineHours: closest.hours,
    visibility: event.visibility,
  };
}

/** A blank form for next Saturday at 7 pm. */
export function emptyEventForm(now: Date = new Date()): EventFormValues {
  const d = new Date(now);
  d.setDate(d.getDate() + ((6 - d.getDay() + 7) % 7 || 7));
  return {
    title: '',
    description: '',
    venue: '',
    date: `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`,
    startTime: '19:00',
    endTime: '22:00',
    capacity: '30',
    maxPlusOnes: 1,
    deadlineHours: 0,
    visibility: 'public',
  };
}
