import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '@/api/client';
import type {
  AuthResponse,
  EventDetail,
  EventInput,
  GuestList,
  Rsvp,
  RsvpStatus,
  StaffMember,
  StaffRole,
  Ticket,
} from '@/api/types';

export const keys = {
  discover: ['events', 'discover'] as const,
  hosting: ['events', 'hosting'] as const,
  event: (id: string) => ['events', id] as const,
  tickets: (scope: 'upcoming' | 'past') => ['tickets', scope] as const,
  guests: (id: string, status?: RsvpStatus, q?: string) =>
    ['guests', id, status ?? 'all', q ?? ''] as const,
  staff: (id: string) => ['staff', id] as const,
};

// ---- auth ---------------------------------------------------------------

export const signInRequest = (email: string, password: string) =>
  api.post<AuthResponse>('/auth/login', { email, password }, false);

export const signUpRequest = (displayName: string, email: string, password: string) =>
  api.post<AuthResponse>('/auth/signup', { displayName, email, password }, false);

// ---- events -------------------------------------------------------------

export function useDiscover() {
  return useQuery({ queryKey: keys.discover, queryFn: () => api.get<EventDetail[]>('/events') });
}

export function useHosting() {
  return useQuery({
    queryKey: keys.hosting,
    queryFn: () => api.get<EventDetail[]>('/events/hosting'),
  });
}

export function useEvent(id: string, inviteCode?: string) {
  return useQuery({
    queryKey: inviteCode ? [...keys.event(id), inviteCode] : keys.event(id),
    // Unlisted events are only visible by code until you RSVP.
    queryFn: () =>
      inviteCode
        ? api.get<EventDetail>(`/events/by-code/${encodeURIComponent(inviteCode)}`)
        : api.get<EventDetail>(`/events/${id}`),
  });
}

export const findEventByCode = (code: string) =>
  api.get<EventDetail>(`/events/by-code/${encodeURIComponent(code.trim())}`);

/** Anything that changes seats can change every list, so refresh them all. */
function useInvalidateEvents() {
  const qc = useQueryClient();
  return () =>
    Promise.all([
      qc.invalidateQueries({ queryKey: ['events'] }),
      qc.invalidateQueries({ queryKey: ['tickets'] }),
      qc.invalidateQueries({ queryKey: ['guests'] }),
    ]);
}

export function useCreateEvent() {
  const invalidate = useInvalidateEvents();
  return useMutation({
    mutationFn: (input: EventInput) => api.post<EventDetail>('/events', input),
    onSuccess: invalidate,
  });
}

export function useUpdateEvent(id: string) {
  const invalidate = useInvalidateEvents();
  return useMutation({
    mutationFn: (input: Partial<EventInput>) => api.patch<EventDetail>(`/events/${id}`, input),
    onSuccess: invalidate,
  });
}

export function useCancelEvent(id: string) {
  const invalidate = useInvalidateEvents();
  return useMutation({
    mutationFn: () => api.post<EventDetail>(`/events/${id}/cancel`),
    onSuccess: invalidate,
  });
}

// ---- RSVPs --------------------------------------------------------------

export function useRsvpActions(eventId: string) {
  const invalidate = useInvalidateEvents();
  const create = useMutation({
    mutationFn: (input: { plusOnes: number; note: string; inviteCode?: string }) =>
      api.post<Rsvp>(`/events/${eventId}/rsvp`, input),
    onSuccess: invalidate,
  });
  const update = useMutation({
    mutationFn: (input: { plusOnes?: number; note?: string }) =>
      api.patch<Rsvp>(`/events/${eventId}/rsvp`, input),
    onSuccess: invalidate,
  });
  const cancel = useMutation({
    mutationFn: () => api.delete<{ rsvp: Rsvp; promoted: number }>(`/events/${eventId}/rsvp`),
    onSuccess: invalidate,
  });
  return { create, update, cancel };
}

export function useTickets(scope: 'upcoming' | 'past') {
  return useQuery({
    queryKey: keys.tickets(scope),
    queryFn: () => api.get<Ticket[]>('/me/rsvps', { scope }),
  });
}

// ---- door ---------------------------------------------------------------

export function useGuestList(eventId: string, status?: RsvpStatus, q?: string) {
  return useQuery({
    queryKey: keys.guests(eventId, status, q),
    queryFn: () => api.get<GuestList>(`/events/${eventId}/rsvps`, { status, q }),
  });
}

export function useCheckIn(eventId: string) {
  const invalidate = useInvalidateEvents();
  const checkIn = useMutation({
    mutationFn: (input: { ticketCode?: string; rsvpId?: string }) =>
      api.post<Rsvp>(`/events/${eventId}/check-ins`, input),
    onSuccess: invalidate,
  });
  const undo = useMutation({
    mutationFn: (rsvpId: string) => api.delete<Rsvp>(`/events/${eventId}/check-ins/${rsvpId}`),
    onSuccess: invalidate,
  });
  return { checkIn, undo };
}

// ---- team ---------------------------------------------------------------

export function useStaff(eventId: string) {
  return useQuery({
    queryKey: keys.staff(eventId),
    queryFn: () => api.get<StaffMember[]>(`/events/${eventId}/staff`),
  });
}

export function useStaffActions(eventId: string) {
  const qc = useQueryClient();
  const refresh = () => qc.invalidateQueries({ queryKey: keys.staff(eventId) });
  const add = useMutation({
    mutationFn: (input: { email: string; role: StaffRole }) =>
      api.post<StaffMember>(`/events/${eventId}/staff`, input),
    onSuccess: refresh,
  });
  const remove = useMutation({
    mutationFn: (userId: string) => api.delete(`/events/${eventId}/staff/${userId}`),
    onSuccess: refresh,
  });
  return { add, remove };
}
