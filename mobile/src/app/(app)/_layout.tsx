import { Redirect, Stack } from 'expo-router';
import { useSession } from '@/auth/session';
import { Loading } from '@/components/ui';
import { colors } from '@/theme';

export default function AppLayout() {
  const { status } = useSession();
  if (status === 'loading') return <Loading />;
  if (status === 'signedOut') return <Redirect href="/sign-in" />;
  return (
    <Stack
      screenOptions={{
        contentStyle: { backgroundColor: colors.bg },
        headerStyle: { backgroundColor: colors.bg },
        headerTintColor: colors.primaryDark,
        headerTitleStyle: { color: colors.text, fontWeight: '700' },
        headerShadowVisible: false,
        headerBackTitle: 'Back',
      }}
    >
      <Stack.Screen name="(tabs)" options={{ headerShown: false }} />
      <Stack.Screen name="event/[id]/index" options={{ title: 'Event' }} />
      <Stack.Screen name="event/[id]/door" options={{ title: 'Door check-in' }} />
      <Stack.Screen name="event/[id]/guests" options={{ title: 'Guest list' }} />
      <Stack.Screen name="event/[id]/team" options={{ title: 'Team' }} />
      <Stack.Screen
        name="event/[id]/edit"
        options={{ title: 'Edit event', presentation: 'modal' }}
      />
      <Stack.Screen name="event-new" options={{ title: 'New event', presentation: 'modal' }} />
    </Stack>
  );
}
