import {
  formatDay,
  formatTime,
  formatWhen,
  ordinal,
  partyLabel,
  relativeStart,
  seatsLabel,
  spacedCode,
  zoneLabel,
} from '@/lib/format';

describe('format helpers', () => {
  const start = '2026-12-12T11:00:00Z'; // 7:00 pm in Kuala Lumpur
  const end = '2026-12-12T14:00:00Z';

  it('formats days and times in the event time zone', () => {
    expect(formatDay(start, 'Asia/Kuala_Lumpur')).toBe('Sat 12 Dec');
    expect(formatTime(start, 'Asia/Kuala_Lumpur')).toBe('7:00 pm');
    expect(formatWhen(start, end, 'Asia/Kuala_Lumpur')).toBe('Sat 12 Dec · 7:00 pm – 10:00 pm');
  });

  it('adds the end day for overnight events', () => {
    expect(formatWhen(start, '2026-12-12T18:00:00Z', 'Asia/Kuala_Lumpur')).toBe(
      'Sat 12 Dec · 7:00 pm – Sun 13 Dec, 2:00 am',
    );
  });

  it('falls back to local time for an unknown zone', () => {
    expect(() => formatDay(start, 'Nowhere/Land')).not.toThrow();
  });

  it('labels zones', () => {
    expect(zoneLabel('Asia/Kuala_Lumpur')).toBe('Kuala Lumpur time');
    expect(zoneLabel('UTC')).toBe('UTC');
  });

  it('counts down to the start', () => {
    const now = new Date('2026-12-12T10:15:00Z');
    expect(relativeStart(start, end, now)).toBe('in 45 min');
    expect(relativeStart(start, end, new Date('2026-12-12T06:00:00Z'))).toBe('in 5 h');
    expect(relativeStart(start, end, new Date('2026-12-11T11:00:00Z'))).toBe('tomorrow');
    expect(relativeStart(start, end, new Date('2026-12-07T11:00:00Z'))).toBe('in 5 days');
    expect(relativeStart(start, end, new Date('2026-12-12T12:00:00Z'))).toBe('happening now');
    expect(relativeStart(start, end, new Date('2026-12-12T15:00:00Z'))).toBe('ended');
  });

  it('describes seats', () => {
    expect(seatsLabel({ capacity: 40, taken: 39, available: 1, waitlisted: 0, checkedIn: 0 })).toBe(
      '1 spot left of 40',
    );
    expect(
      seatsLabel({ capacity: 40, taken: 10, available: 30, waitlisted: 0, checkedIn: 0 }),
    ).toBe('30 spots left of 40');
    expect(seatsLabel({ capacity: 12, taken: 12, available: 0, waitlisted: 3, checkedIn: 0 })).toBe(
      'Full · 3 waiting',
    );
    expect(seatsLabel({ capacity: 12, taken: 12, available: 0, waitlisted: 0, checkedIn: 0 })).toBe(
      'Full',
    );
  });

  it('formats small things', () => {
    expect(partyLabel(1)).toBe('Just you');
    expect(partyLabel(3)).toBe('You + 2');
    expect([1, 2, 3, 4, 11, 12, 13, 21, 22].map(ordinal)).toEqual([
      '1st',
      '2nd',
      '3rd',
      '4th',
      '11th',
      '12th',
      '13th',
      '21st',
      '22nd',
    ]);
    expect(spacedCode('K7Q2M9')).toBe('K7Q-2M9');
  });
});
