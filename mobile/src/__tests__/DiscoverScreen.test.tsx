import { screen, userEvent } from '@testing-library/react-native';
import * as SecureStore from 'expo-secure-store';
import { router } from 'expo-router';
import DiscoverScreen from '@/app/(app)/(tabs)/discover';
import { event, mockApi, renderWithProviders, sam } from './test-utils';

jest.mock('expo-router', () => {
  const { View } = jest.requireActual('react-native');
  return {
    Link: ({ children }: { children: React.ReactNode }) => <View>{children}</View>,
    router: { push: jest.fn() },
  };
});

describe('DiscoverScreen', () => {
  beforeEach(async () => {
    await SecureStore.setItemAsync(
      'doorlist.tokens',
      JSON.stringify({ access: 'a', refresh: 'r' }),
    );
    (router.push as jest.Mock).mockClear();
  });

  it('greets the user and lists upcoming events', async () => {
    mockApi({
      'GET /me': () => ({ body: sam }),
      'GET /events': () => ({ body: [event(), event({ id: 'e2', title: 'Park Run' })] }),
    });
    await renderWithProviders(<DiscoverScreen />, { signedIn: true });
    expect(await screen.findByText('Hi, Sam')).toBeOnTheScreen();
    expect(await screen.findByText('Rooftop Film Night')).toBeOnTheScreen();
    expect(screen.getByText('Park Run')).toBeOnTheScreen();
  });

  it('opens an unlisted event from its invite code', async () => {
    const user = userEvent.setup();
    const calls = mockApi({
      'GET /me': () => ({ body: sam }),
      'GET /events': () => ({ body: [] }),
      'GET /events/by-code/DESAAGM7': () => ({
        body: event({ id: 'agm', visibility: 'unlisted' }),
      }),
    });
    await renderWithProviders(<DiscoverScreen />, { signedIn: true });
    expect(await screen.findByText('Nothing on yet')).toBeOnTheScreen();
    await user.type(screen.getByLabelText('Got an invite code?'), 'desa-agm7');
    await user.press(screen.getByRole('button', { name: 'Open' }));
    expect(calls.some((c) => c.key === 'GET /events/by-code/DESAAGM7')).toBe(true);
    expect(router.push).toHaveBeenCalledWith({
      pathname: '/event/[id]',
      params: { id: 'agm', code: 'DESAAGM7' },
    });
  });

  it('says when a code is unknown', async () => {
    const user = userEvent.setup();
    mockApi({ 'GET /me': () => ({ body: sam }), 'GET /events': () => ({ body: [] }) });
    await renderWithProviders(<DiscoverScreen />, { signedIn: true });
    await screen.findByText('Nothing on yet');
    await user.type(screen.getByLabelText('Got an invite code?'), 'ZZZZZZZZ');
    await user.press(screen.getByRole('button', { name: 'Open' }));
    expect(await screen.findByText('No event uses that code.')).toBeOnTheScreen();
    expect(router.push).not.toHaveBeenCalled();
  });
});
