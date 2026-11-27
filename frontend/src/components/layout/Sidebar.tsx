import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard, ScanLine, History, FileText, LineChart, Sparkles, BookOpen, Settings, X, LucideIcon,
} from 'lucide-react';
import { MODULES, MODULE_ORDER } from '@/lib/modules';
import { usePlatform } from '@/context/PlatformContext';
import { BrandMark } from './BrandMark';

interface Item { to: string; label: string; icon: LucideIcon; trailing?: React.ReactNode }

function NavItem({ item, onNavigate }: { item: Item; onNavigate: () => void }) {
  const Icon = item.icon;
  return (
    <NavLink to={item.to} onClick={onNavigate}
      className={({ isActive }) =>
        `group flex h-9 items-center gap-2.5 rounded px-2.5 text-sm transition-colors ${
          isActive ? 'bg-primary-soft font-medium text-primary' : 'text-muted hover:bg-raised hover:text-ink'
        }`}>
      <Icon className="h-[18px] w-[18px] shrink-0" strokeWidth={1.75} />
      <span className="flex-1 truncate">{item.label}</span>
      {item.trailing}
    </NavLink>
  );
}

export function Sidebar({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { module } = usePlatform();

  const moduleItems: Item[] = MODULE_ORDER.map((key) => {
    const meta = MODULES[key];
    const info = module(key);
    const inDev = info ? info.stage === 'development' : key !== 'malaria';
    return {
      to: meta.path,
      label: meta.short,
      icon: meta.icon,
      trailing: inDev
        ? <span className="rounded-sm bg-caution-soft px-1 text-2xs font-medium text-caution">In dev</span>
        : <span className="h-1.5 w-1.5 rounded-full bg-viable" aria-label="Live" />,
    };
  });

  const groups: { label: string; items: Item[] }[] = [
    { label: 'Workspace', items: [
      { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
      { to: '/analyze', label: 'New analysis', icon: ScanLine },
    ] },
    { label: 'Modules', items: moduleItems },
    { label: 'Records', items: [
      { to: '/history', label: 'Analysis history', icon: History },
      { to: '/reports', label: 'Reports', icon: FileText },
    ] },
    { label: 'Research', items: [
      { to: '/models', label: 'Model performance', icon: LineChart },
      { to: '/assistant', label: 'Assistant', icon: Sparkles },
    ] },
    { label: 'System', items: [
      { to: '/docs', label: 'Documentation', icon: BookOpen },
      { to: '/settings', label: 'Settings', icon: Settings },
    ] },
  ];

  return (
    <>
      {open && <div className="fixed inset-0 z-40 bg-ink/40 lg:hidden" onClick={onClose} aria-hidden="true" />}
      <aside className={`fixed inset-y-0 left-0 z-50 flex w-60 flex-col border-r border-line bg-surface transition-transform lg:translate-x-0 ${open ? 'translate-x-0' : '-translate-x-full'}`}>
        <div className="flex h-14 items-center gap-2.5 px-4">
          <BrandMark className="h-7 w-7" />
          <div className="leading-tight">
            <p className="text-sm font-semibold">MedVision AI</p>
            <p className="text-2xs text-muted">Imaging research</p>
          </div>
          <button onClick={onClose} className="ml-auto rounded p-1 text-muted lg:hidden" aria-label="Close navigation"><X className="h-5 w-5" /></button>
        </div>
        <nav className="flex-1 overflow-y-auto px-3 pb-4 pt-2" aria-label="Main">
          {groups.map((g) => (
            <div key={g.label} className="mb-4">
              <p className="mb-1 px-2.5 text-2xs font-medium text-muted/80">{g.label}</p>
              <div className="space-y-px">{g.items.map((item) => <NavItem key={item.to} item={item} onNavigate={onClose} />)}</div>
            </div>
          ))}
        </nav>
        <p className="border-t border-line px-4 py-3 text-2xs leading-relaxed text-muted">
          Research use only. Outputs are not diagnoses.
        </p>
      </aside>
    </>
  );
}
