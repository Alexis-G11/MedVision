import { ReactNode } from 'react';

export type Tone = 'neutral' | 'primary' | 'positive' | 'negative' | 'caution' | 'danger';
const tones: Record<Tone, string> = {
  neutral: 'bg-raised text-muted border-line',
  primary: 'bg-primary-soft text-primary border-primary/20',
  positive: 'bg-eosin-soft text-eosin border-eosin/25',
  negative: 'bg-viable-soft text-viable border-viable/25',
  caution: 'bg-caution-soft text-caution border-caution/25',
  danger: 'bg-danger-soft text-danger border-danger/25',
};

export function Tag({ tone = 'neutral', children, dot = false, className = '' }: { tone?: Tone; children: ReactNode; dot?: boolean; className?: string }) {
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-sm border px-1.5 py-px text-xs font-medium ${tones[tone]} ${className}`}>
      {dot && <span className="h-1.5 w-1.5 rounded-full bg-current" />}
      {children}
    </span>
  );
}
