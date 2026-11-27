import { createClient, SupabaseClient } from '@supabase/supabase-js';
import { env, missingEnv } from './env';

export const supabase: SupabaseClient | null = missingEnv.length
  ? null
  : createClient(env.supabaseUrl, env.supabaseKey, {
      auth: { persistSession: true, autoRefreshToken: true, detectSessionInUrl: true, flowType: 'pkce' },
    });

export function requireSupabase(): SupabaseClient {
  if (!supabase) throw new Error('Supabase is not configured.');
  return supabase;
}
