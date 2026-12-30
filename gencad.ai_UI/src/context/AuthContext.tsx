import { createContext, ReactNode, useCallback, useContext, useEffect, useState } from 'react';
import { AppUser, supabase, testConnection, toAppUser } from '../supabase';

interface AuthContextValue {
  user: AppUser | null;
  authReady: boolean;
  authBusy: boolean;
  authError: string | null;
  clearAuthError: () => void;
  signInWithGoogle: () => Promise<boolean>;
  signOutUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);
const inFlightProfileSyncs = new Map<string, Promise<void>>();

async function syncUserProfile(user: AppUser): Promise<void> {
  if (inFlightProfileSyncs.has(user.uid)) return inFlightProfileSyncs.get(user.uid);

  const task = (async () => {
    if (!user.email) return;
    const { error } = await supabase.from('users').upsert({
      id: user.uid,
      display_name: (user.displayName || 'CAD Engineer').slice(0, 120),
      email: user.email.slice(0, 200),
      photo_url: (user.photoURL || '').slice(0, 512),
      updated_at: new Date().toISOString(),
    });
    if (error) console.error('Failed to sync Supabase user profile:', error.message);
  })().finally(() => inFlightProfileSyncs.delete(user.uid));

  inFlightProfileSyncs.set(user.uid, task);
  return task;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AppUser | null>(null);
  const [authReady, setAuthReady] = useState(false);
  const [authBusy, setAuthBusy] = useState(false);
  const [authError, setAuthError] = useState<string | null>(null);

  useEffect(() => {
    void testConnection();

    const syncSession = async () => {
      const { data } = await supabase.auth.getSession();
      const nextUser = data.session?.user ? toAppUser(data.session.user) : null;
      setUser(nextUser);
      setAuthReady(true);
      if (nextUser) void syncUserProfile(nextUser);
    };

    void syncSession();

    const { data } = supabase.auth.onAuthStateChange((_event, session) => {
      const nextUser = session?.user ? toAppUser(session.user) : null;
      setUser(nextUser);
      setAuthReady(true);
      if (nextUser) void syncUserProfile(nextUser);
    });

    return () => data.subscription.unsubscribe();
  }, []);

  const signInWithGoogle = useCallback(async (): Promise<boolean> => {
    setAuthBusy(true);
    setAuthError(null);
    const { error } = await supabase.auth.signInWithOAuth({
      provider: 'google',
      options: {
        redirectTo: `${window.location.origin}/studio`,
        queryParams: { prompt: 'select_account' },
      },
    });
    if (error) {
      setAuthError(error.message);
      setAuthBusy(false);
      return false;
    }
    return true;
  }, []);

  const signOutUser = useCallback(async () => {
    setAuthBusy(true);
    setAuthError(null);
    const { error } = await supabase.auth.signOut();
    if (error) setAuthError(error.message);
    setUser(null);
    setAuthBusy(false);
  }, []);

  const clearAuthError = useCallback(() => setAuthError(null), []);

  return (
    <AuthContext.Provider
      value={{ user, authReady, authBusy, authError, clearAuthError, signInWithGoogle, signOutUser }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
