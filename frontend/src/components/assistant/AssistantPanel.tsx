import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Maximize2, Plus, Sparkles, X } from 'lucide-react';
import { api } from '@/lib/api';
import { usePlatform } from '@/context/PlatformContext';
import { ChatThread } from './ChatThread';

export function AssistantPanel() {
  const { assistantOpen, assistantAnalysisId, closeAssistant } = usePlatform();
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [linked, setLinked] = useState<string | null>(null);

  useEffect(() => {
    if (assistantOpen && assistantAnalysisId !== linked) { setConversationId(null); setLinked(assistantAnalysisId); }
  }, [assistantOpen, assistantAnalysisId, linked]);

  useEffect(() => {
    if (!assistantOpen) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') closeAssistant(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [assistantOpen, closeAssistant]);

  if (!assistantOpen) return null;
  return (
    <aside aria-label="Assistant" className="fixed inset-y-0 right-0 z-[60] flex w-full max-w-md animate-panel-in flex-col border-l border-line bg-surface shadow-pop">
      <div className="flex h-14 items-center gap-2 border-b border-line px-4">
        <Sparkles className="h-4 w-4 text-primary" />
        <div className="min-w-0 flex-1">
          <p className="text-sm font-medium">Assistant</p>
          {linked && <p className="truncate text-2xs text-muted">Linked to the analysis you're viewing</p>}
        </div>
        <button onClick={() => setConversationId(null)} className="rounded p-1.5 text-muted hover:bg-raised hover:text-ink" aria-label="New conversation" title="New conversation"><Plus className="h-4 w-4" /></button>
        <Link to="/assistant" onClick={closeAssistant} className="rounded p-1.5 text-muted hover:bg-raised hover:text-ink" aria-label="Open full page" title="Open full page"><Maximize2 className="h-4 w-4" /></Link>
        <button onClick={closeAssistant} className="rounded p-1.5 text-muted hover:bg-raised hover:text-ink" aria-label="Close assistant"><X className="h-4 w-4" /></button>
      </div>
      <ChatThread compact conversationId={conversationId}
        ensureConversation={async () => { const c = await api.createConversation(linked); setConversationId(c.id); return c.id; }} />
    </aside>
  );
}
