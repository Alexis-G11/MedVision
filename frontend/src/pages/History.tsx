import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { ChevronLeft, ChevronRight, Download, History as HistoryIcon, Search, Trash2 } from 'lucide-react';
import { api } from '@/lib/api';
import { useAsync } from '@/hooks/useAsync';
import { useToast } from '@/context/ToastContext';
import { MODULES, MODULE_ORDER } from '@/lib/modules';
import type { AnalysisSummary } from '@/lib/types';
import { PageHeader } from '@/components/ui/PageHeader';
import { Button } from '@/components/ui/Button';
import { ConfirmDialog } from '@/components/ui/Dialog';
import { EmptyState, ErrorState, Skeleton } from '@/components/ui/Feedback';
import { AnalysisTable } from '@/components/AnalysisTable';

const PAGE_SIZE = 20;

export function History() {
  const [params, setParams] = useSearchParams();
  const navigate = useNavigate();
  const toast = useToast();
  const q = params.get('q') ?? '';
  const module = params.get('module') ?? '';
  const reviewStatus = params.get('review') ?? '';
  const page = Math.max(0, Number(params.get('page') ?? 0));
  const [search, setSearch] = useState(q);
  const [pendingDelete, setPendingDelete] = useState<AnalysisSummary | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [exporting, setExporting] = useState(false);

  const update = (next: Record<string, string>) => {
    const merged = new URLSearchParams(params);
    Object.entries(next).forEach(([k, v]) => (v ? merged.set(k, v) : merged.delete(k)));
    if (!('page' in next)) merged.delete('page');
    setParams(merged, { replace: true });
  };

  useEffect(() => {
    const t = window.setTimeout(() => { if (search !== q) update({ q: search }); }, 300);
    return () => window.clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search]);

  const { data, error, loading, reload } = useAsync(
    () => api.analyses({ q, module, reviewStatus, limit: PAGE_SIZE, offset: page * PAGE_SIZE }),
    [q, module, reviewStatus, page],
  );

  const remove = async () => {
    if (!pendingDelete) return;
    setDeleting(true);
    try { await api.deleteAnalysis(pendingDelete.id); toast.success(`${pendingDelete.reference} deleted.`); setPendingDelete(null); await reload(); }
    catch (e) { toast.error(e instanceof Error ? e.message : 'Delete failed.'); }
    finally { setDeleting(false); }
  };

  const exportCsv = async () => {
    setExporting(true);
    try { await api.exportCsv(); } catch (e) { toast.error(e instanceof Error ? e.message : 'Export failed.'); }
    finally { setExporting(false); }
  };

  const filtered = Boolean(q || module || reviewStatus);
  const pages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1;

  return (
    <div>
      <PageHeader title="Analysis history" description="Every analysis you've run, with its model output and your review."
        actions={<Button variant="secondary" onClick={exportCsv} loading={exporting}>{!exporting && <Download className="h-4 w-4" />} Export CSV</Button>} />

      <div className="mb-4 flex flex-col gap-2 sm:flex-row">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
          <input className="input pl-9" placeholder="Search by reference, label or notes" value={search} onChange={(e) => setSearch(e.target.value)} aria-label="Search analyses" />
        </div>
        <select className="input sm:w-48" value={module} onChange={(e) => update({ module: e.target.value })} aria-label="Module">
          <option value="">All modules</option>
          {MODULE_ORDER.map((k) => <option key={k} value={k}>{MODULES[k].short}</option>)}
        </select>
        <select className="input sm:w-44" value={reviewStatus} onChange={(e) => update({ review: e.target.value })} aria-label="Review status">
          <option value="">Any review status</option>
          <option value="unreviewed">Not reviewed</option>
          <option value="agree">Agreed</option>
          <option value="disagree">Disagreed</option>
          <option value="uncertain">Uncertain</option>
        </select>
      </div>

      {error && <ErrorState message={error} onRetry={reload} />}
      <section className="panel">
        {loading && !data && <div className="space-y-2 p-5">{[0, 1, 2, 3, 4].map((i) => <Skeleton key={i} className="h-8" />)}</div>}
        {data && data.items.length === 0 && (
          filtered
            ? <EmptyState icon={<Search className="h-7 w-7" />} title="No analyses match these filters" action={<Button variant="secondary" onClick={() => { setSearch(''); setParams({}, { replace: true }); }}>Clear filters</Button>} />
            : <EmptyState icon={<HistoryIcon className="h-7 w-7" />} title="No analyses yet" action={<Button onClick={() => navigate('/modules/malaria')}>Analyse a cell image</Button>}>Results you run are saved here.</EmptyState>
        )}
        {data && data.items.length > 0 && (
          <>
            <AnalysisTable items={data.items} actions={(a) => (
              <button onClick={() => setPendingDelete(a)} className="rounded p-1.5 text-muted hover:bg-danger-soft hover:text-danger" aria-label={`Delete ${a.reference}`}><Trash2 className="h-4 w-4" /></button>
            )} />
            <div className="flex items-center justify-between border-t border-line px-4 py-2.5 text-xs text-muted">
              <span>{data.total.toLocaleString()} {data.total === 1 ? 'analysis' : 'analyses'}</span>
              <div className="flex items-center gap-2">
                <span>Page {page + 1} of {pages}</span>
                <Button variant="ghost" size="sm" disabled={page === 0} onClick={() => update({ page: String(page - 1) })} aria-label="Previous page"><ChevronLeft className="h-4 w-4" /></Button>
                <Button variant="ghost" size="sm" disabled={page + 1 >= pages} onClick={() => update({ page: String(page + 1) })} aria-label="Next page"><ChevronRight className="h-4 w-4" /></Button>
              </div>
            </div>
          </>
        )}
      </section>

      <ConfirmDialog open={!!pendingDelete} title={`Delete ${pendingDelete?.reference ?? ''}?`} confirmLabel="Delete analysis" tone="danger" busy={deleting}
        onConfirm={remove} onClose={() => setPendingDelete(null)}>
        The result, the stored image and its Grad-CAM overlay are removed permanently.
      </ConfirmDialog>
    </div>
  );
}
