import { screen, userEvent } from '@testing-library/react-native';
import { RsvpPanel } from '@/components/RsvpPanel';
import { event, mockApi, renderWithProviders, rsvp } from './test-utils';

describe('RsvpPanel', () => {
  it('RSVPs with plus-ones and a note', async () => {
    const user = userEvent.setup();
    const calls = mockApi({
      'POST /events/e1/rsvp': () => ({ status: 201, body: rsvp({ plusOnes: 1, partySize: 2 }) }),
    });
    await renderWithProviders(<RsvpPanel event={event()} />);
    await user.press(screen.getByRole('button', { name: 'More plus-ones' }));
    await user.type(screen.getByLabelText('Note for the host (optional)'), 'Vegetarian');
    await user.press(screen.getByRole('button', { name: "RSVP — I'm going" }));
    expect(await screen.findByText("You're in! See you there.")).toBeOnTheScreen();
    expect(calls.find((c) => c.key === 'POST /events/e1/rsvp')?.body).toEqual({
      plusOnes: 1,
      note: 'Vegetarian',
    });
  });

  it('offers the waitlist when the party does not fit', async () => {
    const user = userEvent.setup();
    const calls = mockApi({
      'POST /events/e1/rsvp': () => ({
        status: 201,
        body: rsvp({ status: 'waitlisted', waitlistPosition: 3 }),
      }),
    });
    const full = event({
      seats: { capacity: 10, taken: 10, available: 0, waitlisted: 2, checkedIn: 0 },
    });
    await renderWithProviders(<RsvpPanel event={full} inviteCode="FILM2026" />);
    expect(screen.getByText(/It's full right now/)).toBeOnTheScreen();
    await user.press(screen.getByRole('button', { name: 'Join the waitlist' }));
    expect(await screen.findByText("You're on the waitlist (3rd in line)")).toBeOnTheScreen();
    expect(calls[0]?.body).toMatchObject({ inviteCode: 'FILM2026' });
  });

  it('shows the ticket and asks before cancelling', async () => {
    const user = userEvent.setup();
    const calls = mockApi({
      'DELETE /events/e1/rsvp': () => ({
        body: { rsvp: rsvp({ status: 'cancelled' }), promoted: 1 },
      }),
    });
    await renderWithProviders(<RsvpPanel event={event({ myRsvp: rsvp() })} />);
    expect(screen.getByText('K7Q-2M9')).toBeOnTheScreen();
    await user.press(screen.getByRole('button', { name: "Can't make it" }));
    expect(calls).toHaveLength(0);
    await user.press(screen.getByRole('button', { name: 'Tap again to cancel your RSVP' }));
    expect(await screen.findByText('Your RSVP is cancelled')).toBeOnTheScreen();
    expect(calls.map((c) => c.key)).toEqual(['DELETE /events/e1/rsvp']);
  });

  it('explains a server-side refusal', async () => {
    const user = userEvent.setup();
    mockApi({
      'PATCH /events/e1/rsvp': () => ({
        status: 409,
        body: {
          error: { code: 'not_enough_seats', message: 'Only 0 more seat(s) are free right now.' },
        },
      }),
    });
    await renderWithProviders(<RsvpPanel event={event({ myRsvp: rsvp() })} />);
    await user.press(screen.getByRole('button', { name: 'More plus-ones' }));
    await user.press(screen.getByRole('button', { name: 'Save party size' }));
    expect(await screen.findByText('Only 0 more seat(s) are free right now.')).toBeOnTheScreen();
  });

  it('handles closed and cancelled events', async () => {
    mockApi({});
    const closed = await renderWithProviders(<RsvpPanel event={event({ rsvpOpen: false })} />);
    expect(screen.getByText('RSVPs are closed')).toBeOnTheScreen();
    await closed.unmount();
    await renderWithProviders(<RsvpPanel event={event({ status: 'cancelled' })} />);
    expect(screen.getByText('This event was cancelled')).toBeOnTheScreen();
  });
});
