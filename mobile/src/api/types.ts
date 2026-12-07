// Mirrors docs/openapi.yaml (generated from the API).

export type RsvpStatus = 'going' | 'waitlisted' | 'cancelled' | 'checked_in';
export type StaffRole = 'cohost' | 'door';
export type EventRole = 'host' | StaffRole;
export type Visibility = 'public' | 'unlisted';

export interface User {
  id: string;
  email: string;
  displayName: string;
  createdAt: string;
}

export interface PublicUser {
  id: string;
  displayName: string;
}

export interface AuthResponse {
  access: string;
  refresh: string;
  user: User;
}

export interface Seats {
  capacity: number;
  taken: number;
  available: number;
  waitlisted: number;
  checkedIn: number;
}

export interface Rsvp {
  id: string;
  eventId: string;
  user: PublicUser & { email?: string };
  status: RsvpStatus;
  plusOnes: number;
  partySize: number;
  ticketCode: string | null;
  note: string;
  waitlistPosition: number | null;
  checkedInAt: string | null;
  createdAt: string;
  updatedAt: string;
}

export interface EventSummary {
  id: string;
  title: string;
  venue: string;
  startsAt: string;
  endsAt: string;
  timezone: string;
  status: 'published' | 'cancelled';
  host: PublicUser;
}

export interface Ticket extends Rsvp {
  event: EventSummary;
}

export interface EventDetail extends EventSummary {
  description: string;
  capacity: number;
  maxPlusOnes: number;
  rsvpDeadline: string | null;
  visibility: Visibility;
  inviteCode: string | null;
  cancelledAt: string | null;
  seats: Seats;
  myRole: EventRole | null;
  myRsvp: Rsvp | null;
  rsvpOpen: boolean;
  rsvpClosesAt: string;
  checkInWindow: { opensAt: string; closesAt: string };
  promoted?: number;
}

export interface EventInput {
  title: string;
  description: string;
  venue: string;
  startsAt: string;
  endsAt: string;
  timezone: string;
  capacity: number;
  maxPlusOnes: number;
  rsvpDeadline: string | null;
  visibility: Visibility;
}

export interface GuestCounts {
  going: number;
  waitlisted: number;
  checkedIn: number;
  cancelled: number;
  expectedPeople: number;
  arrivedPeople: number;
}

export interface GuestList {
  counts: GuestCounts;
  rsvps: Rsvp[];
}

export interface StaffMember {
  user: PublicUser & { email: string };
  role: StaffRole;
  addedAt: string;
}
