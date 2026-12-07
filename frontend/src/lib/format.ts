const dateTime = new Intl.DateTimeFormat(undefined, { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
const dateOnly = new Intl.DateTimeFormat(undefined, { day: 'numeric', month: 'short', year: 'numeric' });

export const formatDateTime = (iso: string | null | undefined) => (iso ? dateTime.format(new Date(iso)) : '—');
export const formatDate = (iso: string | null | undefined) => (iso ? dateOnly.format(new Date(iso)) : '—');

export function formatRelative(iso: string): string {
  const seconds = Math.round((Date.now() - new Date(iso).getTime()) / 1000);
  if (seconds < 45) return 'just now';
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} h ago`;
  const days = Math.round(hours / 24);
  if (days < 7) return `${days} d ago`;
  return formatDate(iso);
}

/** Percent for model scores. Never shows 100% or 0%: a model output is not certainty (safety blueprint §17.1). */
export function formatPercent(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—';
  const floor = 10 ** -(digits + 2);
  if (value >= 1 - floor) return `> ${(100 - 10 ** -digits).toFixed(digits)}%`;
  if (value <= floor) return `< ${(10 ** -digits).toFixed(digits)}%`;
  return `${(value * 100).toFixed(digits)}%`;
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

export function initials(name: string | null | undefined, fallback = '?'): string {
  const parts = (name ?? '').trim().split(/\s+/).filter(Boolean);
  if (!parts.length) return fallback;
  return parts.slice(0, 2).map((p) => p[0]!.toUpperCase()).join('');
}

export const metricLabel = (key: string) =>
  ({ accuracy: 'Accuracy', precision: 'Precision', recall: 'Recall (sensitivity)', sensitivity: 'Sensitivity', specificity: 'Specificity', f1: 'F1 score', f1_score: 'F1 score', roc_auc: 'ROC-AUC', pr_auc: 'PR-AUC', loss: 'Loss' } as Record<string, string>)[key] ??
  key.replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase());
