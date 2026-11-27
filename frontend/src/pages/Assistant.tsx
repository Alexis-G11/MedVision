import { useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { MessageSquarePlus, Sparkles, Trash2 } from 'lucide-react';
import { api } from '@/lib/api';
import { useAsync } from '@/hooks/useAsync';
import { usePlatform } from '@/context/PlatformContext';
import { useToast } from '@/context/ToastContext';
import { formatRelative } from '@/lib/format';
import { ChatThread } from '@/components/assistant/ChatThread';
import { EmptyState, ErrorState, Spinner } from '@/components/ui/Feedback';
import { ConfirmDialog } from '@/components/ui/Dialog';

export function Assistant() {
  const { assistantEnabled } = usePlatform();
  const toast = useToast();
  const { data: conversations, error, loading, reload, setData } = useAsync(() => api.conversations(), []);
  const [activeId, setActiveId] = useState<string | null>(null);
  const activeRef = useRef<string | null>(null);
  activeRef.current = activeId;
  const [pendingDelete, setPendingDelete] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);

  if (!assistantEnabled) {
    return (
      <EmptyState icon={<Sparkles className="h-7 w-7" />} title="The assistant isn't available">
        It is switched off on the server. An administrator can enable it by setting an Anthropic API key. See the <Link to="/docs" className="link">documentation</Link>.
      </EmptyState>
    );
  }

  const active = conversations?.find((c) => c.id === activeId);
  const remove = async () => {
    if (!pendingDelete) return;
    setDeleting(true);
    try {
      await api.deleteConversation(pendingDelete);
      setData((all) => (all ?? []).filter((c) => c.id !== pendingDelete));
      if (activeId === pendingDelete) setActiveId(null);
      setPendingDelete(null);
    } catch (e) { toast.error(e instanceof Error ? e.message : 'Delete failed.'); }
    finally { setDeleting(false); }
  };

  return (
    <div className="-my-7 flex h-[calc(100vh-3.5rem)] gap-0 lg:-mx-8">
      <aside className="hidden w-64 shrink-0 flex-col border-r border-line md:flex">
        <div className="p-3">
          <button onClick={() => setActiveId(null)} className="flex h-9 w-full items-center gap-2 rounded border border-line bg-surface px-3 text-sm font-medium hover:bg-raised">
            <MessageSquarePlus className="h-4 w-4" /> New conversation
          </button>
        </div>
        <div className="flex-1 overflow-y-auto px-2 pb-3">
          {loading && !conversations && <Spinner />}
          {error && <div className="p-2"><ErrorState message={error} onRetry={reload} /></div>}
          {conversations?.length === 0 && <p className="px-3 py-6 text-center text-xs text-muted">Your conversations appear here.</p>}
          {conversations?.map((c) => (
            <div key={c.id} className={`group flex items-center rounded ${c.id === activeId ? 'bg-primary-soft' : 'hover:bg-raised'}`}>
              <button onClick={() => setActiveId(c.id)} className="min-w-0 flex-1 px-3 py-2 text-left">
                <p className={`truncate text-sm ${c.id === activeId ? 'font-medium text-primary' : ''}`}>{c.title}</p>
                <p className="text-2xs text-muted">{c.analysisId ? 'Linked analysis, ' : ''}{formatRelative(c.updatedAt ?? c.createdAt)}</p>
              </button>
              <button onClick={() => setPendingDelete(c.id)} className="mr-1 rounded p-1.5 text-muted opacity-0 hover:text-danger focus:opacity-100 group-hover:opacity-100" aria-label={`Delete ${c.title}`}><Trash2 className="h-3.5 w-3.5" /></button>
            </div>
          ))}
        </div>
      </aside>
      <section className="flex min-w-0 flex-1 flex-col bg-surface">
        <div className="flex h-12 items-center border-b border-line px-5">
          <p className="truncate text-sm font-medium">{active?.title ?? 'New conversation'}</p>
          {active?.analysisId && <Link to={`/results/${active.analysisId}`} className="ml-3 text-xs text-primary hover:underline">Open linked analysis</Link>}
        </div>
        <ChatThread conversationId={activeId}
          ensureConversation={async () => {
            const c = await api.createConversation();
            setData((all) => [c, ...(all ?? [])]);
            activeRef.current = c.id;
            setActiveId(c.id);
            return c.id;
          }}
          onTitle={(title) => setData((all) => (all ?? []).map((c) => (c.id === activeRef.current ? { ...c, title } : c)))} />
      </section>
      <ConfirmDialog open={!!pendingDelete} title="Delete this conversation?" confirmLabel="Delete" tone="danger" busy={deleting} onConfirm={remove} onClose={() => setPendingDelete(null)} />
    </div>
  );
}
