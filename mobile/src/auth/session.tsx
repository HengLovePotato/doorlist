import { useQueryClient } from '@tanstack/react-query';
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';
import { api, setTokenListener, setTokens, type Tokens } from '@/api/client';
import type { AuthResponse, User } from '@/api/types';
import { storage } from '@/lib/storage';

export const TOKENS_KEY = 'doorlist.tokens';

type Status = 'loading' | 'signedOut' | 'signedIn';

interface SessionContextValue {
  status: Status;
  user: User | null;
  signIn: (auth: AuthResponse) => Promise<void>;
  signOut: () => Promise<void>;
}

const SessionContext = createContext<SessionContextValue | null>(null);

export function SessionProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [user, setUser] = useState<User | null>(null);
  const [status, setStatus] = useState<Status>('loading');

  const signOut = useCallback(async () => {
    setTokens(null);
    await storage.remove(TOKENS_KEY);
    queryClient.clear();
    setUser(null);
    setStatus('signedOut');
  }, [queryClient]);

  const signIn = useCallback(async ({ access, refresh, user: me }: AuthResponse) => {
    setTokens({ access, refresh });
    await storage.set(TOKENS_KEY, JSON.stringify({ access, refresh }));
    setUser(me);
    setStatus('signedIn');
  }, []);

  // Restore a saved session on launch; the client refreshes an expired access token.
  useEffect(() => {
    let cancelled = false;
    (async () => {
      const raw = await storage.get(TOKENS_KEY);
      let saved: Tokens | null = null;
      try {
        saved = raw ? (JSON.parse(raw) as Tokens) : null;
      } catch {
        saved = null;
      }
      if (!saved?.access || !saved.refresh) {
        if (!cancelled) setStatus('signedOut');
        return;
      }
      setTokens(saved);
      try {
        const me = await api.get<User>('/me');
        if (!cancelled) {
          setUser(me);
          setStatus('signedIn');
        }
      } catch {
        setTokens(null);
        await storage.remove(TOKENS_KEY);
        if (!cancelled) setStatus('signedOut');
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  // Persist rotated tokens; sign out when the refresh token is no longer accepted.
  useEffect(() => {
    setTokenListener((next) => {
      if (next) void storage.set(TOKENS_KEY, JSON.stringify(next));
      else void signOut();
    });
    return () => setTokenListener(null);
  }, [signOut]);

  const value = useMemo(() => ({ status, user, signIn, signOut }), [status, user, signIn, signOut]);
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): SessionContextValue {
  const ctx = useContext(SessionContext);
  if (!ctx) throw new Error('useSession must be used inside <SessionProvider>');
  return ctx;
}

/** For screens that only render when signed in. */
export function useCurrentUser(): User {
  const { user } = useSession();
  if (!user) throw new Error('No active session');
  return user;
}
