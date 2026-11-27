import { FormEvent, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { MailCheck } from 'lucide-react';
import { useAuth } from '@/context/AuthContext';
import { Button } from '@/components/ui/Button';
import { passwordProblem } from '@/lib/validation';
import { AuthLayout, FormError } from './AuthLayout';

export function SignUp() {
  const { signUp } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ fullName: '', email: '', role: '', institution: '', password: '' });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sentTo, setSentTo] = useState<string | null>(null);
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm((f) => ({ ...f, [k]: e.target.value }));

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const problem = passwordProblem(form.password);
    if (problem) { setError(problem); return; }
    setBusy(true);
    setError(null);
    try {
      const { needsConfirmation } = await signUp({ ...form, email: form.email.trim(), fullName: form.fullName.trim() });
      if (needsConfirmation) setSentTo(form.email.trim());
      else navigate('/dashboard', { replace: true });
    } catch (err) { setError(err instanceof Error ? err.message : 'Account could not be created.'); }
    finally { setBusy(false); }
  };

  if (sentTo) {
    return (
      <AuthLayout title="Confirm your email" footer={<Link to="/login" className="link">Back to sign in</Link>}>
        <div className="panel flex gap-3 p-4 text-sm">
          <MailCheck className="h-5 w-5 shrink-0 text-primary" />
          <p>We sent a confirmation link to <strong>{sentTo}</strong>. Open it to activate your account, then sign in.</p>
        </div>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout title="Create an account" subtitle="For researchers and clinicians reviewing imaging models."
      footer={<>Already have an account? <Link to="/login" className="link">Sign in</Link></>}>
      <form onSubmit={submit} className="space-y-4" noValidate>
        <div>
          <label htmlFor="fullName" className="label">Full name</label>
          <input id="fullName" autoComplete="name" required className="input" value={form.fullName} onChange={set('fullName')} />
        </div>
        <div>
          <label htmlFor="email" className="label">Work email</label>
          <input id="email" type="email" autoComplete="email" required className="input" value={form.email} onChange={set('email')} />
        </div>
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label htmlFor="role" className="label">Role <span className="font-normal">(optional)</span></label>
            <input id="role" placeholder="Data scientist" className="input" value={form.role} onChange={set('role')} />
          </div>
          <div>
            <label htmlFor="institution" className="label">Institution <span className="font-normal">(optional)</span></label>
            <input id="institution" autoComplete="organization" className="input" value={form.institution} onChange={set('institution')} />
          </div>
        </div>
        <div>
          <label htmlFor="password" className="label">Password</label>
          <input id="password" type="password" autoComplete="new-password" required className="input" value={form.password} onChange={set('password')} aria-describedby="pw-help" />
          <p id="pw-help" className="mt-1 text-2xs text-muted">At least 10 characters with a letter and a number.</p>
        </div>
        <FormError message={error} />
        <Button type="submit" className="w-full" loading={busy} disabled={!form.fullName || !form.email || !form.password}>Create account</Button>
      </form>
    </AuthLayout>
  );
}
