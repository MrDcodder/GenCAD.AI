import { createClient, User } from '@supabase/supabase-js';

const supabaseUrl = import.meta.env.VITE_SUPABASE_URL;
const supabaseAnonKey = import.meta.env.VITE_SUPABASE_ANON_KEY;

if (!supabaseUrl || !supabaseAnonKey) {
  throw new Error('Missing VITE_SUPABASE_URL or VITE_SUPABASE_ANON_KEY');
}

export const supabase = createClient(supabaseUrl, supabaseAnonKey);

export interface AppUser {
  uid: string;
  id: string;
  email: string | null;
  displayName: string | null;
  photoURL: string | null;
  emailVerified: boolean;
}

export function toAppUser(user: User): AppUser {
  return {
    uid: user.id,
    id: user.id,
    email: user.email ?? null,
    displayName:
      user.user_metadata?.full_name ||
      user.user_metadata?.name ||
      user.email?.split('@')[0] ||
      'CAD Engineer',
    photoURL: user.user_metadata?.avatar_url || user.user_metadata?.picture || null,
    emailVerified: Boolean(user.email_confirmed_at),
  };
}

export async function testConnection(): Promise<boolean> {
  const { error } = await supabase.from('projects').select('id').limit(1);
  if (error) {
    console.error('Supabase connection error:', error.message);
    return false;
  }
  return true;
}
