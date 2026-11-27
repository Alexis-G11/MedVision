export const env = {
  supabaseUrl: (import.meta.env.VITE_SUPABASE_URL ?? '').trim().replace(/\/$/, ''),
  supabaseKey: (import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY ?? '').trim(),
  apiBaseUrl: (import.meta.env.VITE_API_BASE_URL ?? '').trim().replace(/\/$/, ''),
};

export const missingEnv = [
  !env.supabaseUrl && 'VITE_SUPABASE_URL',
  !env.supabaseKey && 'VITE_SUPABASE_PUBLISHABLE_KEY',
  !env.apiBaseUrl && 'VITE_API_BASE_URL',
].filter(Boolean) as string[];
