import { render, screen } from '@testing-library/react-native';
import { EventCard } from '@/components/EventCard';
import { SeatBar } from '@/components/SeatBar';
import { TicketStub } from '@/components/TicketStub';
import { event, rsvp } from './test-utils';

jest.mock('expo-router', () => {
  const { View } = jest.requireActual('react-native');
  return { Link: ({ children }: { children: React.ReactNode }) => <View>{children}</View> };
});

describe('EventCard', () => {
  it('shows date, title, seats and my waitlist place', async () => {
    await render(
      <EventCard
        event={event({
          myRsvp: rsvp({ status: 'waitlisted', waitlistPosition: 2 }),
          seats: { capacity: 10, taken: 10, available: 0, waitlisted: 4, checkedIn: 0 },
        })}
      />,
    );
    expect(screen.getByText('Rooftop Film Night')).toBeOnTheScreen();
    expect(screen.getByText('DEC')).toBeOnTheScreen();
    expect(screen.getByText('12')).toBeOnTheScreen();
    expect(screen.getByText('Waitlist #2')).toBeOnTheScreen();
    expect(screen.getByText('Full · 4 waiting')).toBeOnTheScreen();
  });

  it('marks cancelled events and shows the role for hosts', async () => {
    await render(<EventCard event={event({ status: 'cancelled', myRole: 'door' })} showRole />);
    expect(screen.getByText('Cancelled')).toBeOnTheScreen();
    expect(screen.getByText('Door staff')).toBeOnTheScreen();
  });
});

describe('SeatBar', () => {
  it('reports progress accessibly', async () => {
    await render(
      <SeatBar
        seats={{ capacity: 40, taken: 30, available: 10, waitlisted: 0, checkedIn: 12 }}
        showArrived
      />,
    );
    expect(screen.getByLabelText('30 of 40 seats taken')).toBeOnTheScreen();
    expect(screen.getByText('10 spots left of 40 · 12 arrived')).toBeOnTheScreen();
  });
});

describe('TicketStub', () => {
  const props = {
    title: 'Rooftop Film Night',
    venue: 'Roof',
    startsAt: '2026-12-12T11:00:00Z',
    endsAt: '2026-12-12T14:00:00Z',
    timezone: 'Asia/Kuala_Lumpur',
  };

  it('shows the code to present at the door', async () => {
    await render(<TicketStub {...props} rsvp={rsvp({ plusOnes: 2, partySize: 3 })} />);
    expect(screen.getByText('K7Q-2M9')).toBeOnTheScreen();
    expect(screen.getByText('SHOW THIS AT THE DOOR')).toBeOnTheScreen();
    expect(screen.getByText('You + 2')).toBeOnTheScreen();
    expect(screen.getByText('Sat 12 Dec · 7:00 pm – 10:00 pm')).toBeOnTheScreen();
  });

  it('explains a waitlisted ticket', async () => {
    await render(
      <TicketStub {...props} rsvp={rsvp({ status: 'waitlisted', waitlistPosition: 1 })} />,
    );
    expect(screen.getByText('1st in line')).toBeOnTheScreen();
    expect(screen.getByText('TICKET (ACTIVE ONCE YOU GET A SPOT)')).toBeOnTheScreen();
  });
});
