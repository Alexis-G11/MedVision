import { useState } from 'react';
import { Download, FileSpreadsheet, FileText } from 'lucide-react';
import { api } from '@/lib/api';
import { useAsync } from '@/hooks/useAsync';
import { useToast } from '@/context/ToastContext';
import { PageHeader } from '@/components/ui/PageHeader';
import { Button } from '@/components/ui/Button';
import { EmptyState, ErrorState, Skeleton } from '@/components/ui/Feedback';
import { AnalysisTable } from '@/components/AnalysisTable';

export function Reports() {
  const toast = useToast();
  const [busy, setBusy] = useState<string | null>(null);
  const { data, error, loading, reload } = useAsync(() => api.analyses({ limit: 50 }), []);

  const run = async (key: string, task: () => Promise<void>) => {
    setBusy(key);
    try { await task(); } catch (e) { toast.error(e instanceof Error ? e.message : 'Download failed.'); }
    finally { setBusy(null); }
  };

  return (
    <div>
      <PageHeader title="Reports" description="Download a PDF for any analysis, or export all of your results for your own analysis." />
      <div className="mb-6 grid gap-4 md:grid-cols-2">
        <section className="panel p-5">
          <FileText className="h-5 w-5 text-primary" />
          <h2 className="mt-3 font-semibold">Analysis report (PDF)</h2>
          <p className="mt-1 text-sm text-muted">Model output and class probabilities, the submitted image and Grad-CAM overlay, preprocessing, your review, the model's published test metrics and its documented limitations.</p>
        </section>
        <section className="panel flex flex-col p-5">
          <FileSpreadsheet className="h-5 w-5 text-primary" />
          <h2 className="mt-3 font-semibold">Results export (CSV)</h2>
          <p className="mt-1 flex-1 text-sm text-muted">One row per analysis with probabilities, threshold, model version and review status. Useful for agreement analysis between the model and reviewers.</p>
          <div className="mt-4"><Button variant="secondary" loading={busy === 'csv'} onClick={() => run('csv', api.exportCsv)}>{busy !== 'csv' && <Download className="h-4 w-4" />} Export all results</Button></div>
        </section>
      </div>

      {error && <ErrorState message={error} onRetry={reload} />}
      <section className="panel">
        <h2 className="border-b border-line px-5 py-3.5 text-base font-semibold">Latest analyses</h2>
        {loading && !data && <div className="space-y-2 p-5">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-8" />)}</div>}
        {data && data.items.length === 0 && <EmptyState title="Nothing to report yet">Reports become available after your first analysis.</EmptyState>}
        {data && data.items.length > 0 && (
          <AnalysisTable items={data.items} actions={(a) => (
            <Button variant="ghost" size="sm" loading={busy === a.id} onClick={() => run(a.id, () => api.downloadReport(a.id, a.reference))}>
              {busy !== a.id && <Download className="h-3.5 w-3.5" />} PDF
            </Button>
          )} />
        )}
      </section>
    </div>
  );
}
