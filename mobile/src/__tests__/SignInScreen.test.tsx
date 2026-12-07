import { screen, userEvent, waitFor } from '@testing-library/react-native';
import * as SecureStore from 'expo-secure-store';
import SignInScreen from '@/app/(auth)/sign-in';
import { mockApi, renderWithProviders, sam } from './test-utils';

jest.mock('expo-router', () => {
  const { Text } = jest.requireActual('react-native');
  return {
    Link: ({ children }: { children: string }) => <Text>{children}</Text>,
    router: { push: jest.fn(), back: jest.fn(), replace: jest.fn() },
  };
});

describe('SignInScreen', () => {
  it('validates before calling the API', async () => {
    const user = userEvent.setup();
    const calls = mockApi({});
    await renderWithProviders(<SignInScreen />);
    await user.press(screen.getByRole('button', { name: 'Sign in' }));
    expect(screen.getByText('Enter a valid email address.')).toBeOnTheScreen();
    expect(screen.getByText('Enter your password.')).toBeOnTheScreen();
    expect(calls).toHaveLength(0);
  });

  it('signs in and keeps both tokens in secure storage', async () => {
    const user = userEvent.setup();
    const calls = mockApi({
      'POST /auth/login': () => ({ body: { access: 'a1', refresh: 'r1', user: sam } }),
    });
    await renderWithProviders(<SignInScreen />);
    await user.type(screen.getByLabelText('Email'), 'sam@doorlist.test');
    await user.type(screen.getByLabelText('Password'), 'doorlist-demo');
    await user.press(screen.getByRole('button', { name: 'Sign in' }));
    await waitFor(() =>
      expect(SecureStore.setItemAsync).toHaveBeenCalledWith(
        'doorlist.tokens',
        JSON.stringify({ access: 'a1', refresh: 'r1' }),
      ),
    );
    expect(calls.find((c) => c.key === 'POST /auth/login')?.body).toEqual({
      email: 'sam@doorlist.test',
      password: 'doorlist-demo',
    });
  });

  it('shows the API message for wrong credentials', async () => {
    const user = userEvent.setup();
    mockApi({
      'POST /auth/login': () => ({
        status: 401,
        body: {
          error: { code: 'invalid_credentials', message: 'Email or password is incorrect.' },
        },
      }),
    });
    await renderWithProviders(<SignInScreen />);
    await user.press(screen.getByRole('button', { name: 'Use the host demo account' }));
    await user.press(screen.getByRole('button', { name: 'Sign in' }));
    expect(await screen.findByText('Email or password is incorrect.')).toBeOnTheScreen();
  });
});
