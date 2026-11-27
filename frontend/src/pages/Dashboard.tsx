import { Link, useNavigate } from 'react-router-dom';
import { ScanLine } from 'lucide-react';
import { api } from '@/lib/api';
import { useAsync } from '@/hooks/useAsync';
import { useAuth } from '@/context/AuthContext';
import { usePlatform } from '@/context/PlatformContext';
import { MODULES, MODULE_ORDER, labelTone } from '@/lib/modules';
import { formatPercent } from '@/lib/format';
import { Button } from '@/components/ui/Button';
import { ErrorState, EmptyState, Skeleton } from '@/components/ui/Feedback';
import { ModuleStatus } from '@/components/ui/ModuleStatus';
import { ActivityChart } from '@/components/charts/ActivityChart';
import { AnalysisTable } from '@/components/AnalysisTable';

function greeting() {
  const h = new Date().getHours();
  return h < 12 ? 'Good morning' : h < 18 ? 'Good afternoon' : 'Good evening';
}

export function Dashboard() {
  const { profile } = useAuth();
  const { modules } = usePlatform();
  const navigate = useNavigate();
  const { data, error, loading, reload } = useAsync(() => api.dashboard(), []);
  const firstName = profile?.fullName?.split(' ')[0];

  const metrics = data ? [
    { label: 'Analyses', value: data.totalAnalyses.toLocaleString() },
    { label: 'In the last 7 days', value: data.analysesThisWeek.toLocaleString() },
    { label: 'Mean model probability', value: formatPercent(data.meanConfidence) },
    { label: 'Awaiting your review', value: (data.byReviewStatus.unreviewed ?? 0).toLocaleString() },
  ] : [];
  const labelTotal = data ? Object.values(data.byLabel).reduce((a, b) => a + b, 0) : 0;

  return (
    <div>
      <header className="mb-7 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-sm text-muted">{new Date().toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'long' })}</p>
          <h1 className="mt-0.5 text-2xl font-semibold">{greeting()}{firstName ? `, ${firstName}` : ''}</h1>
        </div>
        <Button onClick={() => navigate('/analyze')}><ScanLine className="h-4 w-4" /> New analysis</Button>
      </header>

      {error && <ErrorState message={error} onRetry={reload} />}

      <section className="mb-6 grid grid-cols-2 gap-px overflow-hidden rounded-lg border border-line bg-line lg:grid-cols-4" aria-label="Summary">
        {loading && !data ? [0, 1, 2, 3].map((i) => <div key={i} className="bg-surface p-5"><Skeleton className="h-3 w-24" /><Skeleton className="mt-3 h-7 w-16" /></div>)
          : metrics.map((m) => (
            <div key={m.label} className="bg-surface p-5">
              <p className="text-xs text-muted">{m.label}</p>
              <p className="mt-1.5 text-3xl font-semibold tracking-tight">{m.value}</p>
            </div>
          ))}
      </section>

      <div className="mb-6 grid gap-6 lg:grid-cols-[1.6fr_1fr]">
        <section className="panel p-5">
          <h2 className="text-base font-semibold">Analyses over the last 14 days</h2>
          <div className="mt-4">{data ? <ActivityChart data={data.daily} /> : <Skeleton className="h-52" />}</div>
        </section>
        <section className="panel p-5">
          <h2 className="text-base font-semibold">Model outputs</h2>
          <p className="text-xs text-muted">Share of your analyses by predicted label</p>
          <div className="mt-5 space-y-4">
            {data && labelTotal === 0 && <p className="text-sm text-muted">No analyses yet.</p>}
            {data && Object.entries(data.byLabel).sort((a, b) => b[1] - a[1]).map(([label, count]) => {
              const tone = labelTone(label);
              return (
                <div key={label}>
                  <div className="flex justify-between text-sm"><span>{label}</span><span className="text-muted">{count} ({Math.round((count / labelTotal) * 100)}%)</span></div>
                  <div className="mt-1.5 h-2 rounded-full bg-raised">
                    <div className={`h-2 rounded-full ${tone === 'positive' ? 'bg-eosin' : tone === 'negative' ? 'bg-viable' : 'bg-primary'}`} style={{ width: `${(count / labelTotal) * 100}%` }} />
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      </div>

      <section className="panel mb-6">
        <div className="flex items-center justify-between border-b border-line px-5 py-3.5">
          <h2 className="text-base font-semibold">Analysis modules</h2>
          <Link to="/models" className="text-sm text-primary hover:underline">Model performance</Link>
        </div>
        <ul>
          {MODULE_ORDER.map((key) => {
            const meta = MODULES[key];
            const info = modules?.find((m) => m.key === key);
            const Icon = meta.icon;
            return (
              <li key={key} className="flex flex-col gap-3 border-b border-line px-5 py-4 last:border-0 sm:flex-row sm:items-center">
                <div className="flex flex-1 items-start gap-3.5">
                  <span className={`mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded ${info?.stage === 'live' ? 'bg-primary-soft text-primary' : 'bg-raised text-muted'}`}><Icon className="h-[18px] w-[18px]" /></span>
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2"><p className="font-medium">{meta.title}</p>{info && <ModuleStatus module={info} />}</div>
                    <p className="text-xs text-muted">{info?.modality ?? ''}{info?.model ? `. Model ${info.model.name} v${info.model.version}` : ''}</p>
                  </div>
                </div>
                <Button variant="secondary" size="sm" onClick={() => navigate(meta.path)}>{info?.stage === 'development' ? 'View status' : 'Open workspace'}</Button>
              </li>
            );
          })}
        </ul>
      </section>

      <section className="panel">
        <div className="flex items-center justify-between border-b border-line px-5 py-3.5">
          <h2 className="text-base font-semibold">Recent analyses</h2>
          <Link to="/history" className="text-sm text-primary hover:underline">View all</Link>
        </div>
        {data && data.recent.length === 0 && (
          <EmptyState icon={<ScanLine className="h-7 w-7" />} title="No analyses yet"
            action={<Button onClick={() => navigate('/modules/malaria')}>Analyse a cell image</Button>}>
            Run your first malaria microscopy analysis and it will appear here.
          </EmptyState>
        )}
        {data && data.recent.length > 0 && <AnalysisTable items={data.recent} />}
        {!data && loading && <div className="space-y-2 p-5">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-8" />)}</div>}
      </section>
    </div>
  );
}
