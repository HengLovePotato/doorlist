import { Redirect, Stack } from 'expo-router';
import { useSession } from '@/auth/session';
import { Loading } from '@/components/ui';
import { colors } from '@/theme';

export default function AuthLayout() {
  const { status } = useSession();
  if (status === 'loading') return <Loading />;
  if (status === 'signedIn') return <Redirect href="/discover" />;
  return (
    <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.bg } }} />
  );
}
