import { Redirect } from 'expo-router';
import { useSession } from '@/auth/session';
import { Loading } from '@/components/ui';

export default function Index() {
  const { status } = useSession();
  if (status === 'loading') return <Loading />;
  return <Redirect href={status === 'signedIn' ? '/discover' : '/sign-in'} />;
}
