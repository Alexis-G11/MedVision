import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Bell, LogOut, Menu, Moon, Search, Sparkles, Sun, UserRound } from 'lucide-react';
import { useTheme } from '@/context/ThemeContext';
import { useAuth } from '@/context/AuthContext';
import { usePlatform } from '@/context/PlatformContext';
import { api } from '@/lib/api';
import { formatRelative, initials } from '@/lib/format';
import type { Notification } from '@/lib/types';

function useOutside(ref: React.RefObject<HTMLElement>, onOutside: () => void) {
  useEffect(() => {
    const handler = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) onOutside(); };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, [ref, onOutside]);
}

const iconBtn = 'relative inline-flex h-9 w-9 items-center justify-center rounded text-muted transition-colors hover:bg-raised hover:text-ink';

function Notifications() {
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<Notification[]>([]);
  const [unread, setUnread] = useState(0);
  const ref = useRef<HTMLDivElement>(null);
  const navigate = useNavigate();
  useOutside(ref, () => setOpen(false));

  const load = async () => {
    try { const data = await api.notifications(); setItems(data.items); setUnread(data.unread); } catch { /* non-critical */ }
  };
  useEffect(() => {
    void load();
    const timer = window.setInterval(load, 60_000);
    const refresh = () => void load();
    window.addEventListener('medvision:analysis-created', refresh);
    return () => { window.clearInterval(timer); window.removeEventListener('medvision:analysis-created', refresh); };
  }, []);

  const markAll = async () => { await api.markRead().catch(() => undefined); setUnread(0); setItems((all) => all.map((n) => ({ ...n, readAt: n.readAt ?? new Date().toISOString() }))); };

  return (
    <div ref={ref} className="relative">
      <button className={iconBtn} onClick={() => setOpen((o) => !o)} aria-label={`Notifications${unread ? `, ${unread} unread` : ''}`} aria-expanded={open}>
        <Bell className="h-[18px] w-[18px]" />
        {unread > 0 && <span className="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-eosin ring-2 ring-surface" />}
      </button>
      {open && (
        <div className="absolute right-0 top-full z-50 mt-2 w-80 animate-menu-in overflow-hidden rounded-md border border-line bg-surface shadow-pop">
          <div className="flex items-center justify-between border-b border-line px-4 py-2.5">
            <p className="text-sm font-medium">Notifications</p>
            {unread > 0 && <button onClick={markAll} className="text-xs text-primary hover:underline">Mark all as read</button>}
          </div>
          <div className="max-h-80 overflow-y-auto">
            {items.length === 0 && <p className="px-4 py-8 text-center text-sm text-muted">You're all caught up.</p>}
            {items.map((n) => (
              <button key={n.id} onClick={() => { setOpen(false); if (!n.readAt) void api.markRead([n.id]).then(load); if (n.link) navigate(n.link); }}
                className="flex w-full gap-3 border-b border-line px-4 py-3 text-left last:border-0 hover:bg-raised">
                <span className={`mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full ${n.readAt ? 'bg-transparent' : 'bg-primary'}`} />
                <span className="min-w-0">
                  <span className="block truncate text-sm font-medium">{n.title}</span>
                  {n.body && <span className="block truncate text-xs text-muted">{n.body}</span>}
                  <span className="mt-0.5 block text-2xs text-muted">{formatRelative(n.createdAt)}</span>
                </span>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function UserMenu() {
  const { profile, session, signOut } = useAuth();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useOutside(ref, () => setOpen(false));
  const name = profile?.fullName || session?.user.email || 'Account';
  return (
    <div ref={ref} className="relative">
      <button onClick={() => setOpen((o) => !o)} aria-expanded={open} aria-label="Account menu"
        className="ml-1 flex h-8 w-8 items-center justify-center rounded-full bg-ink text-2xs font-semibold text-canvas">
        {initials(profile?.fullName || session?.user.email)}
      </button>
      {open && (
        <div className="absolute right-0 top-full z-50 mt-2 w-60 animate-menu-in overflow-hidden rounded-md border border-line bg-surface shadow-pop">
          <div className="border-b border-line px-4 py-3">
            <p className="truncate text-sm font-medium">{name}</p>
            <p className="truncate text-xs text-muted">{session?.user.email}</p>
            {profile?.role && <p className="mt-0.5 truncate text-xs text-muted">{profile.role}{profile.institution ? `, ${profile.institution}` : ''}</p>}
          </div>
          <Link to="/settings" onClick={() => setOpen(false)} className="flex items-center gap-2.5 px-4 py-2.5 text-sm hover:bg-raised"><UserRound className="h-4 w-4 text-muted" /> Profile and settings</Link>
          <button onClick={() => void signOut()} className="flex w-full items-center gap-2.5 px-4 py-2.5 text-sm text-danger hover:bg-danger-soft"><LogOut className="h-4 w-4" /> Sign out</button>
        </div>
      )}
    </div>
  );
}

export function Topbar({ onMenu, onSearch }: { onMenu: () => void; onSearch: () => void }) {
  const { theme, toggleTheme } = useTheme();
  const { assistantEnabled, openAssistant } = usePlatform();
  const isMac = /Mac|iPhone|iPad/.test(navigator.platform);
  return (
    <header className="sticky top-0 z-30 flex h-14 items-center gap-2 border-b border-line bg-surface/90 px-4 backdrop-blur sm:px-6">
      <button className={`${iconBtn} lg:hidden`} onClick={onMenu} aria-label="Open navigation"><Menu className="h-5 w-5" /></button>
      <button onClick={onSearch}
        className="flex h-9 w-full max-w-sm items-center gap-2 rounded border border-line bg-canvas px-3 text-sm text-muted transition-colors hover:border-muted/40">
        <Search className="h-4 w-4" />
        <span className="flex-1 text-left">Search analyses and pages</span>
        <kbd className="hidden rounded-sm border border-line bg-surface px-1.5 text-2xs sm:inline">{isMac ? '⌘' : 'Ctrl'} K</kbd>
      </button>
      <div className="ml-auto flex items-center gap-0.5">
        {assistantEnabled && (
          <button onClick={() => openAssistant()} className="mr-1 hidden h-9 items-center gap-1.5 rounded px-2.5 text-sm font-medium text-primary hover:bg-primary-soft sm:inline-flex">
            <Sparkles className="h-4 w-4" /> Ask assistant
          </button>
        )}
        <Notifications />
        <button className={iconBtn} onClick={toggleTheme} aria-label={theme === 'dark' ? 'Use light theme' : 'Use dark theme'}>
          {theme === 'dark' ? <Sun className="h-[18px] w-[18px]" /> : <Moon className="h-[18px] w-[18px]" />}
        </button>
        <UserMenu />
      </div>
    </header>
  );
}
