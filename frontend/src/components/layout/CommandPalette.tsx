import { useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { CornerDownLeft, FileSearch, Search } from 'lucide-react';
import { api } from '@/lib/api';
import { moduleTitle } from '@/lib/modules';
import type { AnalysisSummary } from '@/lib/types';

const PAGES = [
  { label: 'Dashboard', to: '/dashboard' },
  { label: 'New analysis', to: '/analyze' },
  { label: 'Malaria detection workspace', to: '/modules/malaria' },
  { label: 'Bone fracture module', to: '/modules/fracture' },
  { label: 'Brain tumor module', to: '/modules/brain-tumor' },
  { label: 'Analysis history', to: '/history' },
  { label: 'Reports', to: '/reports' },
  { label: 'Model performance', to: '/models' },
  { label: 'Assistant', to: '/assistant' },
  { label: 'Documentation', to: '/docs' },
  { label: 'Settings', to: '/settings' },
];

export function CommandPalette({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<AnalysisSummary[]>([]);
  const [active, setActive] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);
  const navigate = useNavigate();

  useEffect(() => { if (open) { setQuery(''); setActive(0); setTimeout(() => inputRef.current?.focus(), 0); } }, [open]);

  useEffect(() => {
    const term = query.trim();
    if (term.length < 2) { setResults([]); return; }
    const timer = window.setTimeout(() => {
      api.analyses({ q: term, limit: 6 }).then((p) => setResults(p.items)).catch(() => setResults([]));
    }, 200);
    return () => window.clearTimeout(timer);
  }, [query]);

  const entries = useMemo(() => {
    const q = query.trim().toLowerCase();
    const pages = PAGES.filter((p) => !q || p.label.toLowerCase().includes(q)).map((p) => ({ key: p.to, label: p.label, hint: 'Page', to: p.to }));
    const analyses = results.map((a) => ({ key: a.id, label: `${a.reference}  ${a.predictedLabel ?? ''}`, hint: moduleTitle(a.module), to: `/results/${a.id}` }));
    return [...analyses, ...pages];
  }, [query, results]);

  useEffect(() => { setActive(0); }, [entries.length]);

  if (!open) return null;
  const go = (to: string) => { onClose(); navigate(to); };

  return (
    <div className="fixed inset-0 z-[70] flex items-start justify-center bg-ink/40 px-4 pt-[12vh]" onMouseDown={onClose}>
      <div role="dialog" aria-label="Search" onMouseDown={(e) => e.stopPropagation()}
        className="w-full max-w-lg animate-menu-in overflow-hidden rounded-lg border border-line bg-surface shadow-pop">
        <div className="flex items-center gap-2.5 border-b border-line px-4">
          <Search className="h-4 w-4 text-muted" />
          <input ref={inputRef} value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Type a reference, label or page"
            className="h-12 flex-1 bg-transparent text-sm outline-none placeholder:text-muted/70"
            onKeyDown={(e) => {
              if (e.key === 'Escape') onClose();
              if (e.key === 'ArrowDown') { e.preventDefault(); setActive((i) => Math.min(entries.length - 1, i + 1)); }
              if (e.key === 'ArrowUp') { e.preventDefault(); setActive((i) => Math.max(0, i - 1)); }
              if (e.key === 'Enter' && entries[active]) go(entries[active].to);
            }} />
        </div>
        <ul className="max-h-80 overflow-y-auto py-1.5" role="listbox">
          {entries.length === 0 && <li className="px-4 py-6 text-center text-sm text-muted">No matches.</li>}
          {entries.map((e, i) => (
            <li key={e.key} role="option" aria-selected={i === active}>
              <button onMouseEnter={() => setActive(i)} onClick={() => go(e.to)}
                className={`flex w-full items-center gap-3 px-4 py-2 text-left text-sm ${i === active ? 'bg-primary-soft text-primary' : ''}`}>
                {e.hint === 'Page' ? <CornerDownLeft className="h-3.5 w-3.5 text-muted" /> : <FileSearch className="h-3.5 w-3.5 text-muted" />}
                <span className="flex-1 truncate">{e.label}</span>
                <span className="text-2xs text-muted">{e.hint}</span>
              </button>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
