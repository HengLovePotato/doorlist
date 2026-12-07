import type { RsvpStatus, Seats } from '@/api/types';

function fmt(iso: string, timeZone: string | undefined, options: Intl.DateTimeFormatOptions) {
  const date = new Date(iso);
  try {
    return new Intl.DateTimeFormat('en-GB', { ...options, timeZone }).format(date);
  } catch {
    // Unknown zone on this device: fall back to local time.
    return new Intl.DateTimeFormat('en-GB', options).format(date);
  }
}

/** "Sat 12 Dec" in the event's time zone. */
export function formatDay(iso: string, timeZone?: string) {
  return fmt(iso, timeZone, { weekday: 'short', day: 'numeric', month: 'short' });
}

/** "7:00 pm" in the event's time zone. */
export function formatTime(iso: string, timeZone?: string) {
  return fmt(iso, timeZone, { hour: 'numeric', minute: '2-digit', hour12: true }).replace(
    /\s?([ap])\.?m\.?/i,
    (_, p: string) => ` ${p.toLowerCase()}m`,
  );
}

/** "Sat 12 Dec · 7:00 pm – 10:00 pm" (adds the end day when it differs). */
export function formatWhen(startsAt: string, endsAt: string, timeZone?: string) {
  const startDay = formatDay(startsAt, timeZone);
  const endDay = formatDay(endsAt, timeZone);
  const end =
    endDay === startDay
      ? formatTime(endsAt, timeZone)
      : `${endDay}, ${formatTime(endsAt, timeZone)}`;
  return `${startDay} · ${formatTime(startsAt, timeZone)} – ${end}`;
}

/** "Kuala Lumpur time" from "Asia/Kuala_Lumpur". */
export function zoneLabel(timeZone: string) {
  if (timeZone === 'UTC') return 'UTC';
  const city = timeZone.split('/').pop() ?? timeZone;
  return `${city.replace(/_/g, ' ')} time`;
}

/** Short countdown: "in 45 min", "in 3 h", "in 5 days", "happening now", "ended". */
export function relativeStart(startsAt: string, endsAt: string, now: Date = new Date()) {
  const start = new Date(startsAt).getTime();
  const end = new Date(endsAt).getTime();
  const t = now.getTime();
  if (t >= end) return 'ended';
  if (t >= start) return 'happening now';
  const minutes = Math.round((start - t) / 60_000);
  if (minutes < 60) return `in ${Math.max(minutes, 1)} min`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `in ${hours} h`;
  const days = Math.round(hours / 24);
  return days === 1 ? 'tomorrow' : `in ${days} days`;
}

export function seatsLabel(seats: Seats) {
  if (seats.available > 0) {
    return `${seats.available} ${seats.available === 1 ? 'spot' : 'spots'} left of ${seats.capacity}`;
  }
  return seats.waitlisted > 0 ? `Full · ${seats.waitlisted} waiting` : 'Full';
}

export const statusLabel: Record<RsvpStatus, string> = {
  going: 'Going',
  waitlisted: 'Waitlisted',
  cancelled: 'Cancelled',
  checked_in: 'Checked in',
};

export function partyLabel(partySize: number) {
  return partySize === 1 ? 'Just you' : `You + ${partySize - 1}`;
}

export function ordinal(n: number) {
  const s = ['th', 'st', 'nd', 'rd'];
  const v = n % 100;
  return `${n}${s[(v - 20) % 10] ?? s[v] ?? s[0]}`;
}

/** Format a ticket code for reading aloud: "K7Q-2M9". */
export function spacedCode(code: string) {
  return code.length === 6 ? `${code.slice(0, 3)}-${code.slice(3)}` : code;
}
