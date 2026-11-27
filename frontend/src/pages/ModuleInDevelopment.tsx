import { Link } from 'react-router-dom';
import { Wrench } from 'lucide-react';
import type { ModuleInfo } from '@/lib/types';
import { MODULES } from '@/lib/modules';
import { PageHeader } from '@/components/ui/PageHeader';
import { ModuleStatus } from '@/components/ui/ModuleStatus';

export function ModuleInDevelopment({ module }: { module: ModuleInfo }) {
  const Icon = MODULES.malaria.icon;
  return (
    <div>
      <PageHeader title={module.title} meta={<ModuleStatus module={module} />} description={module.description} />
      <div className="grid gap-6 lg:grid-cols-[1.4fr_1fr]">
        <section className="panel p-6">
          <div className="flex items-center gap-3">
            <span className="flex h-10 w-10 items-center justify-center rounded bg-caution-soft text-caution"><Wrench className="h-5 w-5" /></span>
            <div>
              <h2 className="font-semibold">This module isn't accepting analyses yet</h2>
              <p className="text-sm text-muted">Uploads open once its model has been trained, evaluated on a held-out test set and deployed.</p>
            </div>
          </div>
          <dl className="mt-6 grid gap-4 text-sm sm:grid-cols-2">
            <div><dt className="text-xs text-muted">Imaging modality</dt><dd className="mt-0.5">{module.modality}</dd></div>
            <div><dt className="text-xs text-muted">Planned outputs</dt><dd className="mt-0.5">{module.labels.join(', ')}</dd></div>
          </dl>
        </section>
        <section className="panel flex flex-col items-start p-6">
          <Icon className="h-6 w-6 text-primary" />
          <p className="mt-3 font-medium">Malaria detection is live</p>
          <p className="mt-1 text-sm text-muted">Analyse thin blood smear cell images while this module is in development.</p>
          <Link to="/modules/malaria" className="mt-4 text-sm font-medium text-primary hover:underline">Open the malaria workspace</Link>
        </section>
      </div>
    </div>
  );
}
