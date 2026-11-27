import { missingEnv } from '@/lib/env';
import { AuthLayout } from './AuthLayout';

export function SetupRequired() {
  return (
    <AuthLayout title="Finish connecting the platform" subtitle="The frontend is missing configuration values.">
      <p className="text-sm">Add these to <code className="rounded-sm bg-raised px-1">frontend/.env.local</code> and restart the dev server:</p>
      <ul className="mt-3 space-y-1.5">
        {missingEnv.map((name) => <li key={name}><code className="rounded-sm border border-line bg-surface px-1.5 py-0.5 text-xs">{name}</code></li>)}
      </ul>
      <p className="mt-5 text-sm text-muted">See docs/SETUP_GUIDE.md in the repository for where to find each value.</p>
    </AuthLayout>
  );
}
