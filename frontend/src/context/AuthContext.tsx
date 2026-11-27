import { createContext, ReactNode, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import type { Session } from '@supabase/supabase-js';
import { requireSupabase, supabase } from '@/lib/supabase';
import { api } from '@/lib/api';
import type { Profile } from '@/lib/types';

interface SignUpInput { email: string; password: string; fullName: string; role?: string; institution?: string }

interface AuthValue {
  session: Session | null;
  profile: Profile | null;
  loading: boolean;
  recovering: boolean;
  signIn: (email: string, password: string) => Promise<void>;
  signUp: (input: SignUpInput) => Promise<{ needsConfirmation: boolean }>;
  signOut: () => Promise<void>;
  sendPasswordReset: (email: string) => Promise<void>;
  updatePassword: (password: string) => Promise<void>;
  refreshProfile: () => Promise<void>;
  setProfile: (p: Profile) => void;
}

const AuthContext = createContext<AuthValue | null>(null);
const origin = () => window.location.origin;

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [loading, setLoading] = useState(true);
  const [recovering, setRecovering] = useState(false);

  useEffect(() => {
    if (!supabase) { setLoading(false); return; }
    supabase.auth.getSession().then(({ data }) => { setSession(data.session); setLoading(false); });
    const { data } = supabase.auth.onAuthStateChange((event, next) => {
      if (event === 'PASSWORD_RECOVERY') setRecovering(true);
      setSession(next);
      if (!next) setProfile(null);
    });
    return () => data.subscription.unsubscribe();
  }, []);

  const refreshProfile = useCallback(async () => {
    try { setProfile(await api.me()); } catch { /* surfaced by pages that need it */ }
  }, []);

  const userId = session?.user.id;
  useEffect(() => { if (userId) void refreshProfile(); }, [userId, refreshProfile]);

  useEffect(() => {
    const handler = () => { void supabase?.auth.signOut(); };
    window.addEventListener('medvision:unauthorized', handler);
    return () => window.removeEventListener('medvision:unauthorized', handler);
  }, []);

  const value = useMemo<AuthValue>(() => ({
    session, profile, loading, recovering, refreshProfile, setProfile,
    async signIn(email, password) {
      const { error } = await requireSupabase().auth.signInWithPassword({ email, password });
      if (error) throw new Error(error.message === 'Invalid login credentials' ? 'Email or password is incorrect.' : error.message);
    },
    async signUp({ email, password, fullName, role, institution }) {
      const { data, error } = await requireSupabase().auth.signUp({
        email, password,
        options: { emailRedirectTo: `${origin()}/dashboard`, data: { full_name: fullName, role: role ?? '', institution: institution ?? '' } },
      });
      if (error) throw new Error(error.message);
      return { needsConfirmation: !data.session };
    },
    async signOut() { await supabase?.auth.signOut(); setProfile(null); },
    async sendPasswordReset(email) {
      const { error } = await requireSupabase().auth.resetPasswordForEmail(email, { redirectTo: `${origin()}/reset-password` });
      if (error) throw new Error(error.message);
    },
    async updatePassword(password) {
      const { error } = await requireSupabase().auth.updateUser({ password });
      if (error) throw new Error(error.message);
      setRecovering(false);
    },
  }), [session, profile, loading, recovering, refreshProfile]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error('useAuth must be used inside AuthProvider');
  return value;
}
