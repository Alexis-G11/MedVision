import { labelTone } from '@/lib/modules';
import { Tag } from './Tag';

export function LabelTag({ label, unable = false }: { label: string | null; unable?: boolean }) {
  if (unable) return <Tag tone="caution">Unable to assess</Tag>;
  if (!label) return <span className="text-muted">—</span>;
  const tone = labelTone(label);
  return <Tag tone={tone === 'neutral' ? 'primary' : tone}>{label}</Tag>;
}

const REVIEW = {
  unreviewed: { text: 'Not reviewed', tone: 'neutral' },
  agree: { text: 'Agreed', tone: 'negative' },
  disagree: { text: 'Disagreed', tone: 'danger' },
  uncertain: { text: 'Uncertain', tone: 'caution' },
} as const;

export function ReviewTag({ status }: { status: keyof typeof REVIEW }) {
  const r = REVIEW[status] ?? REVIEW.unreviewed;
  return <Tag tone={r.tone}>{r.text}</Tag>;
}
