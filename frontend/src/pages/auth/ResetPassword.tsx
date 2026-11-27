import { FormEvent, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '@/context/AuthContext';
import { Button } from '@/components/ui/Button';
import { AuthLayout, FormError } from './AuthLayout';
import { passwordProblem } from '@/lib/validation';

export function ResetPassword() {
  const { session, updatePassword } = useAuth();
  const navigate = useNavigate();
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!session) {
    return (
      <AuthLayout title="Link expired" footer={<Link to="/forgot-password" className="link">Request a new link</Link>}>
        <p className="text-sm text-muted">This password reset link is invalid or has expired.</p>
      </AuthLayout>
    );
  }

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const problem = passwordProblem(password);
    if (problem) { setError(problem); return; }
    if (password !== confirm) { setError('The passwords do not match.'); return; }
    setBusy(true);
    setError(null);
    try { await updatePassword(password); navigate('/dashboard', { replace: true }); }
    catch (err) { setError(err instanceof Error ? err.message : 'The password could not be updated.'); }
    finally { setBusy(false); }
  };

  return (
    <AuthLayout title="Choose a new password">
      <form onSubmit={submit} className="space-y-4">
        <div>
          <label htmlFor="pw" className="label">New password</label>
          <input id="pw" type="password" autoComplete="new-password" className="input" value={password} onChange={(e) => setPassword(e.target.value)} />
        </div>
        <div>
          <label htmlFor="pw2" className="label">Confirm new password</label>
          <input id="pw2" type="password" autoComplete="new-password" className="input" value={confirm} onChange={(e) => setConfirm(e.target.value)} />
        </div>
        <FormError message={error} />
        <Button type="submit" className="w-full" loading={busy}>Update password</Button>
      </form>
    </AuthLayout>
  );
}
