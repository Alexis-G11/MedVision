import type { ModuleInfo } from '@/lib/types';
import { Tag } from './Tag';

/** Product stage first; for live modules, also whether a model is deployed on the server. */
export function ModuleStatus({ module, detailed = false }: { module: ModuleInfo; detailed?: boolean }) {
  if (module.stage === 'development') return <Tag tone="caution" dot>In development</Tag>;
  if (!detailed || module.deployment.state === 'deployed') return <Tag tone="negative" dot>Live</Tag>;
  return (
    <span className="inline-flex gap-1.5">
      <Tag tone="negative" dot>Live</Tag>
      <Tag tone={module.deployment.state === 'error' ? 'danger' : 'neutral'}>
        {module.deployment.state === 'error' ? 'Model failed to load' : 'Awaiting model deployment'}
      </Tag>
    </span>
  );
}
