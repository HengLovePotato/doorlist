import { screen, userEvent } from '@testing-library/react-native';
import { ApiError } from '@/api/client';
import { describeCheckInError, DoorCheckIn } from '@/components/DoorCheckIn';
import { mockApi, renderWithProviders, rsvp } from './test-utils';

describe('DoorCheckIn', () => {
  it('normalises the typed code, checks the guest in and can undo', async () => {
    const user = userEvent.setup();
    const calls = mockApi({
      'POST /events/e1/check-ins': () => ({
        status: 201,
        body: rsvp({ status: 'checked_in', plusOnes: 1, partySize: 2, note: 'Bringing kuih' }),
      }),
      'DELETE /events/e1/check-ins/r1': () => ({ body: rsvp() }),
    });
    await renderWithProviders(<DoorCheckIn eventId="e1" />);
    await user.type(screen.getByLabelText('Ticket code'), 'k7q-2m9');
    await user.press(screen.getByRole('button', { name: 'Check in' }));
    expect(await screen.findByText('Sam Lee is in')).toBeOnTheScreen();
    expect(screen.getByText('Guest + 1 · “Bringing kuih”')).toBeOnTheScreen();
    expect(calls[0]?.body).toEqual({ ticketCode: 'K7Q2M9' });

    await user.press(screen.getByRole('button', { name: 'Undo' }));
    expect(await screen.findByText('Undid check-in for Sam Lee')).toBeOnTheScreen();
  });

  it('flags a duplicate scan', async () => {
    const user = userEvent.setup();
    mockApi({
      'POST /events/e1/check-ins': () => ({
        status: 409,
        body: {
          error: {
            code: 'already_checked_in',
            message: 'Sam Lee is already checked in.',
            guest: 'Sam Lee',
            checkedInAt: '2026-12-12T11:05:00Z',
          },
        },
      }),
    });
    await renderWithProviders(<DoorCheckIn eventId="e1" timeZone="Asia/Kuala_Lumpur" />);
    await user.type(screen.getByLabelText('Ticket code'), 'K7Q2M9');
    await user.press(screen.getByRole('button', { name: 'Check in' }));
    expect(await screen.findByText('Sam Lee is already in')).toBeOnTheScreen();
    expect(screen.getByText('Checked in at 7:05 pm.')).toBeOnTheScreen();
  });

  it('describes every door error', () => {
    const err = (code: string, details: Record<string, unknown> = {}) =>
      new ApiError(409, code, `raw ${code}`, {}, details);
    expect(
      describeCheckInError(err('not_on_list', { guest: 'Wendy', status: 'waitlisted' })),
    ).toMatchObject({
      title: "Wendy isn't on the list",
      message: 'Their RSVP is waitlisted.',
    });
    expect(describeCheckInError(err('ticket_not_found')).title).toBe('No ticket with that code');
    expect(
      describeCheckInError(
        err('check_in_not_open', { opensAt: '2026-12-12T09:00:00Z' }),
        'Asia/Kuala_Lumpur',
      ).message,
    ).toBe('It opens at 5:00 pm.');
    expect(describeCheckInError(err('event_cancelled')).title).toBe('raw event_cancelled');
    expect(describeCheckInError(new Error('x')).title).toBe('Something went wrong.');
  });
});
