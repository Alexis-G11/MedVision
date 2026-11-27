import { useNavigate } from 'react-router-dom';
import { usePlatform } from '@/context/PlatformContext';
import { MODULES, MODULE_ORDER } from '@/lib/modules';
import { PageHeader } from '@/components/ui/PageHeader';
import { ModuleStatus } from '@/components/ui/ModuleStatus';
import { ErrorState, Spinner } from '@/components/ui/Feedback';

export function NewAnalysis() {
  const { modules, modulesError, refreshModules } = usePlatform();
  const navigate = useNavigate();
  return (
    <div>
      <PageHeader title="New analysis" description="Choose the imaging module that matches your image. Each module runs its own model with its own preprocessing." />
      {modulesError && <ErrorState message={modulesError} onRetry={refreshModules} />}
      {!modules && !modulesError && <Spinner />}
      {modules && (
        <div className="grid gap-4 md:grid-cols-3">
          {MODULE_ORDER.map((key) => {
            const info = modules.find((m) => m.key === key);
            if (!info) return null;
            const meta = MODULES[key];
            const Icon = meta.icon;
            const live = info.stage === 'live';
            return (
              <button key={key} onClick={() => navigate(meta.path)}
                className={`panel flex flex-col p-5 text-left transition-colors ${live ? 'hover:border-primary/50' : 'opacity-80 hover:opacity-100'}`}>
                <div className="flex items-start justify-between">
                  <span className={`flex h-10 w-10 items-center justify-center rounded ${live ? 'bg-primary-soft text-primary' : 'bg-raised text-muted'}`}><Icon className="h-5 w-5" /></span>
                  <ModuleStatus module={info} />
                </div>
                <p className="mt-4 font-semibold">{info.title}</p>
                <p className="mt-0.5 text-xs text-muted">{info.modality}</p>
                <p className="mt-3 flex-1 text-sm text-muted">{info.description}</p>
                <p className="mt-4 text-xs">Outputs: {info.labels.join(', ')}</p>
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
