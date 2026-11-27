import { FormEvent, ReactNode, useEffect, useState } from 'react';
import { api } from '@/lib/api';
import { supabase } from '@/lib/supabase';
import { useAuth } from '@/context/AuthContext';
import { useTheme } from '@/context/ThemeContext';
import { useToast } from '@/context/ToastContext';
import { formatDate } from '@/lib/format';
import { PageHeader } from '@/components/ui/PageHeader';
import { Button } from '@/components/ui/Button';
import { passwordProblem } from '@/lib/validation';

function Block({ title, description, children }: { title: string; description: string; children: ReactNode }) {
  return (
    <section className="grid gap-5 border-b border-line py-8 first:pt-0 last:border-0 md:grid-cols-[260px_1fr]">
      <div><h2 className="font-semibold">{title}</h2><p className="mt-1 text-sm text-muted">{description}</p></div>
      <div className="max-w-lg">{children}</div>
    </section>
  );
}

function Choice<T extends string>({ value, options, onChange, label }: { value: T; options: { value: T; label: string }[]; onChange: (v: T) => void; label: string }) {
  return (
    <div className="inline-flex rounded bg-raised p-1" role="radiogroup" aria-label={label}>
      {options.map((o) => (
        <button key={o.value} role="radio" aria-checked={value === o.value} onClick={() => onChange(o.value)}
          className={`rounded-sm px-3 py-1.5 text-sm ${value === o.value ? 'bg-surface font-medium shadow-sm' : 'text-muted hover:text-ink'}`}>{o.label}</button>
      ))}
    </div>
  );
}

export function Settings() {
  const { profile, session, setProfile, signOut } = useAuth();
  const { theme, setTheme } = useTheme();
  const toast = useToast();
  const [form, setForm] = useState({ fullName: '', role: '', institution: '' });
  const [saving, setSaving] = useState(false);
  const [password, setPassword] = useState({ next: '', confirm: '' });
  const [changing, setChanging] = useState(false);

  useEffect(() => {
    if (profile) setForm({ fullName: profile.fullName ?? '', role: profile.role ?? '', institution: profile.institution ?? '' });
  }, [profile]);

  const saveProfile = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try { setProfile(await api.updateMe(form)); toast.success('Profile saved.'); }
    catch (err) { toast.error(err instanceof Error ? err.message : 'The profile could not be saved.'); }
    finally { setSaving(false); }
  };

  const savePreference = async (prefs: Record<string, unknown>) => {
    try { setProfile(await api.updateMe({ preferences: prefs })); }
    catch (err) { toast.error(err instanceof Error ? err.message : 'The preference could not be saved.'); }
  };

  const changePassword = async (e: FormEvent) => {
    e.preventDefault();
    const problem = passwordProblem(password.next);
    if (problem) { toast.error(problem); return; }
    if (password.next !== password.confirm) { toast.error('The passwords do not match.'); return; }
    setChanging(true);
    const { error } = await supabase!.auth.updateUser({ password: password.next });
    setChanging(false);
    if (error) toast.error(error.message);
    else { setPassword({ next: '', confirm: '' }); toast.success('Password updated.'); }
  };

  const signOutEverywhere = async () => {
    await supabase?.auth.signOut({ scope: 'global' });
    await signOut();
  };

  const dirty = profile && (form.fullName !== (profile.fullName ?? '') || form.role !== (profile.role ?? '') || form.institution !== (profile.institution ?? ''));

  return (
    <div>
      <PageHeader title="Settings" />
      <div className="panel px-6 py-8">
        <Block title="Profile" description="Shown in the app and on PDF reports you generate.">
          <form onSubmit={saveProfile} className="space-y-4">
            <div><label htmlFor="fullName" className="label">Full name</label><input id="fullName" className="input" maxLength={120} value={form.fullName} onChange={(e) => setForm({ ...form, fullName: e.target.value })} /></div>
            <div className="grid gap-4 sm:grid-cols-2">
              <div><label htmlFor="role" className="label">Role</label><input id="role" className="input" maxLength={80} value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })} /></div>
              <div><label htmlFor="inst" className="label">Institution</label><input id="inst" className="input" maxLength={160} value={form.institution} onChange={(e) => setForm({ ...form, institution: e.target.value })} /></div>
            </div>
            <div><label className="label">Email</label><p className="text-sm">{session?.user.email}</p></div>
            <Button type="submit" loading={saving} disabled={!dirty}>Save profile</Button>
          </form>
        </Block>

        <Block title="Appearance" description="Theme for this browser and the default background of the image viewer.">
          <div className="space-y-5">
            <div><p className="label">Theme</p><Choice label="Theme" value={theme} onChange={setTheme} options={[{ value: 'light', label: 'Light' }, { value: 'dark', label: 'Dark' }]} /></div>
            <div><p className="label">Image viewer background</p>
              <Choice label="Viewer background" value={profile?.preferences.viewerBackground ?? 'dark'} onChange={(v) => void savePreference({ viewerBackground: v })}
                options={[{ value: 'dark', label: 'Dark' }, { value: 'light', label: 'Light' }]} />
            </div>
          </div>
        </Block>

        <Block title="Password" description="Use at least 10 characters with a letter and a number.">
          <form onSubmit={changePassword} className="space-y-4">
            <div><label htmlFor="np" className="label">New password</label><input id="np" type="password" autoComplete="new-password" className="input" value={password.next} onChange={(e) => setPassword({ ...password, next: e.target.value })} /></div>
            <div><label htmlFor="cp" className="label">Confirm new password</label><input id="cp" type="password" autoComplete="new-password" className="input" value={password.confirm} onChange={(e) => setPassword({ ...password, confirm: e.target.value })} /></div>
            <Button type="submit" variant="secondary" loading={changing} disabled={!password.next}>Update password</Button>
          </form>
        </Block>

        <Block title="Sessions" description={`Account created ${formatDate(profile?.createdAt ?? session?.user.created_at)}.`}>
          <Button variant="secondary" onClick={() => void signOutEverywhere()}>Sign out on all devices</Button>
        </Block>
      </div>
    </div>
  );
}
