import {
  emptyEventForm,
  formValuesFromEvent,
  validateEventForm,
  validateSignIn,
  validateSignUp,
  type EventFormValues,
} from '@/lib/validation';

const now = new Date(2026, 11, 7, 9, 0); // 7 Dec 2026, 09:00 local
const base: EventFormValues = {
  title: 'Lantern walk',
  description: '',
  venue: 'North gate',
  date: '2026-12-12',
  startTime: '19:00',
  endTime: '21:30',
  capacity: '25',
  maxPlusOnes: 1,
  deadlineHours: 24,
  visibility: 'public',
};

describe('auth validation', () => {
  it('checks sign-in fields', () => {
    expect(validateSignIn('nope', '')).toEqual({
      email: 'Enter a valid email address.',
      password: 'Enter your password.',
    });
    expect(validateSignIn(' sam@doorlist.test ', 'x')).toEqual({});
  });

  it('checks sign-up fields', () => {
    expect(validateSignUp('', 'a@b.co', 'short')).toEqual({
      displayName: 'Tell people who you are.',
      password: 'Use at least 8 characters.',
    });
    expect(validateSignUp('Sam', 'a@b.co', 'long-enough')).toEqual({});
  });
});

describe('validateEventForm', () => {
  it('builds the API payload from local date and times', () => {
    const { errors, input } = validateEventForm(base, { now, timeZone: 'Asia/Kuala_Lumpur' });
    expect(errors).toEqual({});
    expect(input).toMatchObject({
      title: 'Lantern walk',
      capacity: 25,
      maxPlusOnes: 1,
      timezone: 'Asia/Kuala_Lumpur',
      visibility: 'public',
    });
    expect(new Date(input!.startsAt)).toEqual(new Date(2026, 11, 12, 19, 0));
    expect(new Date(input!.endsAt)).toEqual(new Date(2026, 11, 12, 21, 30));
    expect(new Date(input!.rsvpDeadline!)).toEqual(new Date(2026, 11, 11, 19, 0));
  });

  it('treats an end before the start as the next day', () => {
    const { input } = validateEventForm({ ...base, startTime: '22:00', endTime: '01:00' }, { now });
    expect(new Date(input!.endsAt)).toEqual(new Date(2026, 11, 13, 1, 0));
  });

  it('reports every invalid field', () => {
    const { errors, input } = validateEventForm(
      { ...base, title: 'Hi', venue: '', capacity: '0', date: '2026-02-31' },
      { now },
    );
    expect(input).toBeUndefined();
    expect(Object.keys(errors).sort()).toEqual(['capacity', 'date', 'title', 'venue']);
  });

  it('rejects past starts when creating but not when editing', () => {
    const past = { ...base, date: '2026-12-01' };
    expect(validateEventForm(past, { now }).errors.startTime).toBe('Pick a time in the future.');
    expect(validateEventForm(past, { now, requireFuture: false }).errors).toEqual({});
  });

  it('rejects equal and too-short times', () => {
    expect(validateEventForm({ ...base, endTime: '19:00' }, { now }).errors.endTime).toBe(
      'End must be after the start.',
    );
    expect(validateEventForm({ ...base, endTime: '19:10' }, { now }).errors.endTime).toBe(
      'Events last at least 15 minutes.',
    );
    expect(validateEventForm({ ...base, startTime: '7pm' }, { now }).errors.startTime).toBe(
      'Use 24-hour HH:MM.',
    );
  });

  it('round-trips an existing event into the form', () => {
    const start = new Date(2026, 11, 12, 19, 0);
    const values = formValuesFromEvent({
      title: 'Film night',
      description: 'Blankets',
      venue: 'Roof',
      startsAt: start.toISOString(),
      endsAt: new Date(2026, 11, 12, 22, 0).toISOString(),
      capacity: 40,
      maxPlusOnes: 2,
      rsvpDeadline: new Date(start.getTime() - 2 * 3600_000).toISOString(),
      visibility: 'unlisted',
    });
    expect(values).toMatchObject({
      date: '2026-12-12',
      startTime: '19:00',
      endTime: '22:00',
      capacity: '40',
      deadlineHours: 2,
      visibility: 'unlisted',
    });
  });

  it('defaults new events to next Saturday evening', () => {
    expect(emptyEventForm(now)).toMatchObject({ date: '2026-12-12', startTime: '19:00' });
  });
});
