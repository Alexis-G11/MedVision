import { useParams } from 'react-router-dom';
import { usePlatform } from '@/context/PlatformContext';
import { ErrorState, Spinner } from '@/components/ui/Feedback';
import type { ModuleKey } from '@/lib/types';
import { ModuleWorkspace } from './ModuleWorkspace';
import { ModuleInDevelopment } from './ModuleInDevelopment';
import { NotFound } from './NotFound';

export function ModuleRoute() {
  const { key } = useParams<{ key: ModuleKey }>();
  const { modules, modulesError, refreshModules } = usePlatform();
  if (modulesError) return <ErrorState message={modulesError} onRetry={refreshModules} />;
  if (!modules) return <Spinner />;
  const info = modules.find((m) => m.key === key);
  if (!info) return <NotFound />;
  return info.stage === 'live' ? <ModuleWorkspace key={info.key} module={info} /> : <ModuleInDevelopment module={info} />;
}
