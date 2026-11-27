import { FormEvent, useState } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '@/context/AuthContext';
import { Button } from '@/components/ui/Button';
import { AuthLayout, FormError } from './AuthLayout';

export function ForgotPassword() {
  const { sendPasswordReset } = useAuth();
  const [email, setEmail] = useState('');
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try { await sendPasswordReset(email.trim()); setSent(true); }
    catch (err) { setError(err instanceof Error ? err.message : 'The reset email could not be sent.'); }
    finally { setBusy(false); }
  };

  return (
    <AuthLayout title="Reset your password" subtitle="We'll email you a link to choose a new password."
      footer={<Link to="/login" className="link">Back to sign in</Link>}>
      {sent ? (
        <p className="panel p-4 text-sm">If an account exists for <strong>{email}</strong>, a reset link is on its way. The link expires after one hour.</p>
      ) : (
        <form onSubmit={submit} className="space-y-4">
          <div>
            <label htmlFor="email" className="label">Email</label>
            <input id="email" type="email" autoComplete="email" required className="input" value={email} onChange={(e) => setEmail(e.target.value)} />
          </div>
          <FormError message={error} />
          <Button type="submit" className="w-full" loading={busy} disabled={!email}>Send reset link</Button>
        </form>
      )}
    </AuthLayout>
  );
}
