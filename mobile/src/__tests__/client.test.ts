import { api, ApiError, setTokenListener, setTokens } from '@/api/client';

const json = (status: number, body: unknown) =>
  Promise.resolve({ status, ok: status < 400, json: () => Promise.resolve(body) } as Response);

describe('api client', () => {
  const fetchMock = jest.fn();
  beforeEach(() => {
    fetchMock.mockReset();
    globalThis.fetch = fetchMock;
    setTokens(null);
    setTokenListener(null);
  });

  it('sends the bearer token and drops empty query params', async () => {
    fetchMock.mockReturnValue(json(200, []));
    setTokens({ access: 'abc', refresh: 'r' });
    await api.get('/events/e1/rsvps', { status: 'going', q: undefined });
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe('http://localhost:8000/api/v1/events/e1/rsvps?status=going');
    expect(init.headers.Authorization).toBe('Bearer abc');
  });

  it('turns the error envelope into an ApiError with fields and extra details', async () => {
    fetchMock.mockReturnValue(
      json(409, {
        error: {
          code: 'not_enough_seats',
          message: 'Only 1 more seat(s) are free right now.',
          seatsAvailable: 1,
          fields: { plusOnes: ['Too many'] },
        },
      }),
    );
    const err = (await api.patch('/events/e1/rsvp', { plusOnes: 3 }).catch((e) => e)) as ApiError;
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(409);
    expect(err.code).toBe('not_enough_seats');
    expect(err.details).toEqual({ seatsAvailable: 1 });
    expect(err.field('plusOnes')).toBe('Too many');
  });

  it('refreshes an expired access token once and retries the request', async () => {
    const listener = jest.fn();
    setTokenListener(listener);
    setTokens({ access: 'old', refresh: 'refresh-1' });
    fetchMock
      .mockReturnValueOnce(json(401, { error: { code: 'invalid_token', message: 'expired' } }))
      .mockReturnValueOnce(json(200, { access: 'new', refresh: 'refresh-2' }))
      .mockReturnValueOnce(json(200, { id: 'u1' }));

    await expect(api.get('/me')).resolves.toEqual({ id: 'u1' });
    expect(fetchMock.mock.calls[1][0]).toBe('http://localhost:8000/api/v1/auth/refresh');
    expect(JSON.parse(fetchMock.mock.calls[1][1].body)).toEqual({ refresh: 'refresh-1' });
    expect(fetchMock.mock.calls[2][1].headers.Authorization).toBe('Bearer new');
    expect(listener).toHaveBeenCalledWith({ access: 'new', refresh: 'refresh-2' });
  });

  it('signs out when the refresh token is rejected', async () => {
    const listener = jest.fn();
    setTokenListener(listener);
    setTokens({ access: 'old', refresh: 'bad' });
    fetchMock
      .mockReturnValueOnce(json(401, { error: { code: 'invalid_token', message: 'expired' } }))
      .mockReturnValueOnce(json(401, { error: { code: 'invalid_token', message: 'nope' } }));
    const err = (await api.get('/me').catch((e) => e)) as ApiError;
    expect(err.status).toBe(401);
    expect(listener).toHaveBeenCalledWith(null);
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it('does not attach tokens or refresh for sign-in calls', async () => {
    setTokens({ access: 'abc', refresh: 'r' });
    fetchMock.mockReturnValue(
      json(401, { error: { code: 'invalid_credentials', message: 'Wrong' } }),
    );
    const err = (await api
      .post('/auth/login', { email: 'a', password: 'b' }, false)
      .catch((e) => e)) as ApiError;
    expect(err.code).toBe('invalid_credentials');
    expect(fetchMock.mock.calls[0][1].headers.Authorization).toBeUndefined();
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it('reports network failures as a friendly ApiError', async () => {
    fetchMock.mockRejectedValue(new TypeError('Failed to fetch'));
    const err = (await api.get('/events').catch((e) => e)) as ApiError;
    expect(err.code).toBe('network');
    expect(err.status).toBe(0);
  });
});
