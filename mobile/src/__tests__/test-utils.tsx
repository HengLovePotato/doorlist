import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render } from '@testing-library/react-native';
import type { ReactElement } from 'react';
import type { EventDetail, Rsvp, User } from '@/api/types';
import { SessionProvider, useSession } from '@/auth/session';

type Handler = (body: unknown, url: URL) => { status?: number; body?: unknown };

/** Route fetch calls by "METHOD /path" (path without /api/v1 and query string). */
export function mockApi(routes: Record<string, Handler>) {
  const calls: { key: string; body: unknown; url: URL; headers: Record<string, string> }[] = [];
  globalThis.fetch = jest.fn(async (input: string, init?: RequestInit) => {
    const url = new URL(input);
    const path = url.pathname.replace(/^\/api\/v1/, '');
    const key = `${init?.method ?? 'GET'} ${path}`;
    const body = init?.body ? JSON.parse(String(init.body)) : undefined;
    calls.push({ key, body, url, headers: (init?.headers ?? {}) as Record<string, string> });
    const handler = routes[key];
    const res = handler
      ? handler(body, url)
      : { status: 404, body: { error: { code: 'not_found', message: key } } };
    const status = res.status ?? 200;
    return { status, ok: status < 400, json: async () => res.body } as Response;
  }) as unknown as typeof fetch;
  return calls;
}

/** Mirrors the (app) layout: screens only mount once the saved session is restored. */
function SignedInGate({ children }: { children: ReactElement }) {
  const { status } = useSession();
  return status === 'signedIn' ? children : null;
}

export function renderWithProviders(ui: ReactElement, { signedIn = false } = {}) {
  // gcTime: Infinity avoids React Query's garbage-collection timers keeping Jest alive.
  const client = new QueryClient({
    defaultOptions: {
      queries: { retry: false, gcTime: Infinity },
      mutations: { retry: false, gcTime: Infinity },
    },
  });
  return render(
    <QueryClientProvider client={client}>
      <SessionProvider>{signedIn ? <SignedInGate>{ui}</SignedInGate> : ui}</SessionProvider>
    </QueryClientProvider>,
  );
}

export const sam: User = {
  id: 'u-sam',
  email: 'sam@doorlist.test',
  displayName: 'Sam Lee',
  createdAt: '2026-12-01T00:00:00Z',
};

export function rsvp(over: Partial<Rsvp> = {}): Rsvp {
  return {
    id: 'r1',
    eventId: 'e1',
    user: { id: sam.id, displayName: sam.displayName },
    status: 'going',
    plusOnes: 0,
    partySize: 1,
    ticketCode: 'K7Q2M9',
    note: '',
    waitlistPosition: null,
    checkedInAt: null,
    createdAt: '2026-12-01T00:00:00Z',
    updatedAt: '2026-12-01T00:00:00Z',
    ...over,
  };
}

export function event(over: Partial<EventDetail> = {}): EventDetail {
  return {
    id: 'e1',
    title: 'Rooftop Film Night',
    description: 'Bring a blanket.',
    venue: 'Level 9 Rooftop',
    startsAt: '2026-12-12T11:00:00Z',
    endsAt: '2026-12-12T14:00:00Z',
    timezone: 'Asia/Kuala_Lumpur',
    status: 'published',
    host: { id: 'u-maya', displayName: 'Maya Rahman' },
    capacity: 10,
    maxPlusOnes: 2,
    rsvpDeadline: null,
    visibility: 'public',
    inviteCode: 'FILM2026',
    cancelledAt: null,
    seats: { capacity: 10, taken: 4, available: 6, waitlisted: 0, checkedIn: 0 },
    myRole: null,
    myRsvp: null,
    rsvpOpen: true,
    rsvpClosesAt: '2026-12-12T11:00:00Z',
    checkInWindow: { opensAt: '2026-12-12T09:00:00Z', closesAt: '2026-12-12T14:00:00Z' },
    ...over,
  };
}
