import { FormEvent, KeyboardEvent, useEffect, useRef, useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { ArrowUp, Square } from 'lucide-react';
import { api } from '@/lib/api';
import type { ChatMessage } from '@/lib/types';

const STARTERS = [
  'What does a model probability of 0.87 mean for a single cell image?',
  'Explain what the Grad-CAM overlay can and cannot tell me.',
  'Why does this platform use patient-level splits?',
  'Help me write a reviewer comment for a disagreed result.',
];

interface Props {
  conversationId: string | null;
  ensureConversation: () => Promise<string>;
  onTitle?: (title: string) => void;
  compact?: boolean;
}

export function ChatThread({ conversationId, ensureConversation, onTitle, compact = false }: Props) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [streaming, setStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const skipLoad = useRef<string | null>(null);

  useEffect(() => {
    setError(null);
    if (!conversationId) { setMessages([]); return; }
    if (skipLoad.current === conversationId) { skipLoad.current = null; return; }
    setLoading(true);
    api.messages(conversationId).then(setMessages).catch((e) => setError(e.message)).finally(() => setLoading(false));
  }, [conversationId]);

  useEffect(() => { endRef.current?.scrollIntoView({ block: 'end' }); }, [messages]);
  useEffect(() => () => abortRef.current?.abort(), []);

  const send = async (text: string) => {
    const content = text.trim();
    if (!content || streaming) return;
    setError(null);
    setInput('');
    setStreaming(true);
    const now = new Date().toISOString();
    const pendingId = `pending-${Date.now()}`;
    setMessages((m) => [...m, { id: `u-${Date.now()}`, role: 'user', content, createdAt: now }, { id: pendingId, role: 'assistant', content: '', createdAt: now }]);
    const controller = new AbortController();
    abortRef.current = controller;
    try {
      let id = conversationId;
      if (!id) { id = await ensureConversation(); skipLoad.current = id; }
      await api.streamMessage(id, content, {
        onDelta: (t) => setMessages((m) => m.map((msg) => (msg.id === pendingId ? { ...msg, content: msg.content + t } : msg))),
        onDone: ({ messageId, title }) => {
          setMessages((m) => m.map((msg) => (msg.id === pendingId ? { ...msg, id: messageId } : msg)));
          if (title) onTitle?.(title);
        },
        onError: (message) => setError(message),
      }, controller.signal);
    } catch (e) {
      if ((e as Error).name !== 'AbortError') setError(e instanceof Error ? e.message : 'The message could not be sent.');
    } finally {
      setMessages((m) => m.filter((msg) => !(msg.id === pendingId && !msg.content)));
      setStreaming(false);
      abortRef.current = null;
    }
  };

  const onSubmit = (e: FormEvent) => { e.preventDefault(); void send(input); };
  const onKey = (e: KeyboardEvent<HTMLTextAreaElement>) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); void send(input); } };

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className={`flex-1 overflow-y-auto ${compact ? 'px-4' : 'px-4 sm:px-8'} py-5`}>
        {loading && <p className="text-sm text-muted">Loading conversation…</p>}
        {!loading && messages.length === 0 && (
          <div className="mx-auto max-w-xl">
            <p className="font-medium">Ask about results, methods or the platform.</p>
            <p className="mt-1 text-sm text-muted">The assistant explains; it does not diagnose. Linked analyses are shared with it as text only.</p>
            <div className="mt-4 grid gap-2">
              {STARTERS.map((s) => (
                <button key={s} onClick={() => void send(s)} className="rounded border border-line px-3 py-2 text-left text-sm text-muted hover:border-primary/40 hover:text-ink">{s}</button>
              ))}
            </div>
          </div>
        )}
        <div className="mx-auto max-w-2xl space-y-5">
          {messages.map((m) => m.role === 'user' ? (
            <div key={m.id} className="flex justify-end">
              <p className="max-w-[85%] whitespace-pre-wrap rounded-lg rounded-br-sm bg-primary px-3.5 py-2 text-sm text-primary-ink">{m.content}</p>
            </div>
          ) : (
            <div key={m.id} className="prose-chat text-sm leading-relaxed">
              {m.content ? <ReactMarkdown remarkPlugins={[remarkGfm]}>{m.content}</ReactMarkdown> : <span className="inline-block h-4 w-2 animate-pulse bg-muted/50" aria-label="Assistant is typing" />}
            </div>
          ))}
          {error && <p role="alert" className="rounded border border-danger/25 bg-danger-soft px-3 py-2 text-xs text-danger">{error}</p>}
          <div ref={endRef} />
        </div>
      </div>
      <form onSubmit={onSubmit} className="border-t border-line p-3">
        <div className="mx-auto flex max-w-2xl items-end gap-2 rounded-md border border-line bg-surface p-1.5 focus-within:border-primary focus-within:ring-2 focus-within:ring-primary/20">
          <textarea value={input} onChange={(e) => setInput(e.target.value)} onKeyDown={onKey} rows={1} maxLength={8000}
            placeholder="Message the assistant" aria-label="Message"
            className="max-h-40 min-h-[36px] flex-1 resize-none bg-transparent px-2 py-2 text-sm outline-none placeholder:text-muted/70" />
          {streaming ? (
            <button type="button" onClick={() => abortRef.current?.abort()} className="flex h-9 w-9 items-center justify-center rounded bg-raised text-ink" aria-label="Stop"><Square className="h-3.5 w-3.5" /></button>
          ) : (
            <button type="submit" disabled={!input.trim()} className="flex h-9 w-9 items-center justify-center rounded bg-primary text-primary-ink disabled:opacity-40" aria-label="Send"><ArrowUp className="h-4 w-4" /></button>
          )}
        </div>
      </form>
    </div>
  );
}
