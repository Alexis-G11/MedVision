import { ReactNode } from 'react';
import { AlertTriangle, Loader2, RefreshCw } from 'lucide-react';
import { Button } from './Button';

export function Spinner({ label = 'Loading' }: { label?: string }) {
  return (
    <div role="status" className="flex items-center justify-center gap-2 py-16 text-sm text-muted">
      <Loader2 className="h-4 w-4 animate-spin" /> {label}
    </div>
  );
}

export function Skeleton({ className = '' }: { className?: string }) {
  return <div className={`animate-pulse rounded bg-raised ${className}`} />;
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="panel flex flex-col items-start gap-3 p-5 sm:flex-row sm:items-center">
      <AlertTriangle className="h-5 w-5 shrink-0 text-danger" />
      <p className="flex-1 text-sm">{message}</p>
      {onRetry && <Button variant="secondary" size="sm" onClick={onRetry}><RefreshCw className="h-3.5 w-3.5" /> Try again</Button>}
    </div>
  );
}

export function EmptyState({ icon, title, children, action }: { icon?: ReactNode; title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center px-6 py-14 text-center">
      {icon && <div className="mb-3 text-muted">{icon}</div>}
      <p className="font-medium">{title}</p>
      {children && <div className="mt-1 max-w-sm text-sm text-muted">{children}</div>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function Notice({ tone = 'caution', children, icon }: { tone?: 'caution' | 'primary' | 'danger'; children: ReactNode; icon?: ReactNode }) {
  const cls = { caution: 'bg-caution-soft text-caution border-caution/25', primary: 'bg-primary-soft text-primary border-primary/20', danger: 'bg-danger-soft text-danger border-danger/25' }[tone];
  return <div className={`flex items-start gap-2.5 rounded border px-3 py-2.5 text-xs leading-relaxed ${cls}`}>{icon}<div className="flex-1">{children}</div></div>;
}
