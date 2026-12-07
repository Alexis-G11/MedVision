import { useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { LineChart } from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { useAsync } from '@/hooks/useAsync';
import { usePlatform } from '@/context/PlatformContext';
import { MODULES, MODULE_ORDER } from '@/lib/modules';
import { formatDate, metricLabel } from '@/lib/format';
import type { ModelCard, ModuleInfo, ModuleKey } from '@/lib/types';
import { PageHeader } from '@/components/ui/PageHeader';
import { ModuleStatus } from '@/components/ui/ModuleStatus';
import { EmptyState, ErrorState, Notice, Spinner } from '@/components/ui/Feedback';
import { ConfusionMatrix } from '@/components/charts/ConfusionMatrix';
import { TrainingCurves } from '@/components/charts/TrainingCurves';

function Section({ title, children, note }: { title: string; children: React.ReactNode; note?: string }) {
  return (
    <section className="panel p-5">
      <h2 className="text-base font-semibold">{title}</h2>
      {note && <p className="mt-0.5 text-xs text-muted">{note}</p>}
      <div className="mt-4">{children}</div>
    </section>
  );
}

function Rows({ rows }: { rows: [string, React.ReactNode][] }) {
  return (
    <dl className="divide-y divide-line text-sm">
      {rows.map(([k, v]) => <div key={k} className="grid grid-cols-[160px_1fr] gap-3 py-2"><dt className="text-muted">{k}</dt><dd className="break-words">{v ?? '—'}</dd></div>)}
    </dl>
  );
}

function CardView({ card }: { card: ModelCard }) {
  const [curve, setCurve] = useState<'loss' | 'accuracy'>('loss');
  const ev = card.evaluation;
  const p = card.preprocessing;
  const ds = card.dataset;
  const hasAccuracy = card.training_history.some((h) => h.train_accuracy !== null || h.val_accuracy !== null);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
        <h2 className="text-xl font-semibold">{card.name} <span className="font-normal text-muted">v{card.version}</span></h2>
        <span className="text-sm text-muted">{card.framework}{card.released_at ? `, released ${formatDate(card.released_at)}` : ''}</span>
      </div>

      {ev && Object.keys(ev.metrics).length > 0 ? (
        <Section title="Held-out test evaluation"
          note={[ev.n_images && `${ev.n_images.toLocaleString()} images`, ev.n_patients && `${ev.n_patients} patients`, ev.evaluated_at && `evaluated ${formatDate(ev.evaluated_at)}`].filter(Boolean).join(', ') || undefined}>
          <div className="grid grid-cols-2 gap-px overflow-hidden rounded border border-line bg-line sm:grid-cols-3 lg:grid-cols-6">
            {Object.entries(ev.metrics).map(([k, v]) => (
              <div key={k} className="bg-surface p-4"><p className="text-xs text-muted">{metricLabel(k)}</p><p className="mt-1 text-xl font-semibold">{v <= 1 ? v.toFixed(4) : v.toLocaleString()}</p></div>
            ))}
          </div>
          {ev.confusion_matrix && <div className="mt-5"><ConfusionMatrix labels={ev.confusion_matrix.labels} matrix={ev.confusion_matrix.matrix} /></div>}
          {ev.notes && <p className="mt-4 text-sm text-muted">{ev.notes}</p>}
        </Section>
      ) : (
        <Notice tone="primary">The test-set evaluation hasn't been published in this model card yet. Metrics appear here once the final evaluation is recorded.</Notice>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <Section title="Training history" note={card.training_history.length ? `${card.training_history.length} epochs` : undefined}>
          {card.training_history.length ? (
            <>
              {hasAccuracy && (
                <div className="mb-3 inline-flex rounded bg-raised p-0.5 text-xs" role="tablist">
                  {(['loss', 'accuracy'] as const).map((m) => <button key={m} role="tab" aria-selected={curve === m} onClick={() => setCurve(m)} className={`rounded-sm px-2.5 py-1 ${curve === m ? 'bg-surface font-medium shadow-sm' : 'text-muted'}`}>{m === 'loss' ? 'Loss' : 'Accuracy'}</button>)}
                </div>
              )}
              <TrainingCurves history={card.training_history} metric={curve} />
            </>
          ) : <p className="text-sm text-muted">No training history recorded in the model card.</p>}
        </Section>
        <Section title="Validation metrics" note="Used for model selection and tuning, not final performance">
          {Object.keys(card.validation_metrics).length
            ? <Rows rows={Object.entries(card.validation_metrics).map(([k, v]) => [metricLabel(k), v.toFixed(4)])} />
            : <p className="text-sm text-muted">No validation metrics recorded.</p>}
        </Section>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Section title="Preprocessing" note="Applied identically at training and inference">
          <Rows rows={[
            ['Input size', `${p.input_size[1]} × ${p.input_size[0]} px`],
            ['Interpolation', p.interpolation],
            ['Colour mode', p.color_mode],
            ['Scaling', `divide by ${p.scale}`],
            ['Normalisation', p.mean && p.std ? `mean [${p.mean.join(', ')}], std [${p.std.join(', ')}]` : 'none beyond scaling'],
            ['Output', `${card.output}${card.output === 'sigmoid_logit' ? `, threshold ${card.decision_threshold}` : ''}`],
            ['Labels', card.labels.join(', ')],
            ['Grad-CAM layer', card.gradcam?.target_layer ?? 'not configured'],
          ]} />
        </Section>
        <Section title="Dataset">
          <Rows rows={[
            ['Dataset', ds.name ?? '—'],
            ['Split strategy', ds.split_strategy ?? '—'],
            ['Train', ds.train_images ? `${Number(ds.train_images).toLocaleString()} images${ds.train_patients ? `, ${ds.train_patients} patients` : ''}` : '—'],
            ['Validation', ds.val_images ? `${Number(ds.val_images).toLocaleString()} images${ds.val_patients ? `, ${ds.val_patients} patients` : ''}` : '—'],
            ['Test', ds.test_images ? `${Number(ds.test_images).toLocaleString()} images${ds.test_patients ? `, ${ds.test_patients} patients` : ''}` : '—'],
            ...Object.entries(card.training).filter(([, v]) => v !== null && v !== '').map(([k, v]) => [metricLabel(k), String(v)] as [string, string]),
          ]} />
        </Section>
      </div>

      {(card.calibration || card.abstention || card.ood || card.quality_gate) && (
        <Section title="Safety controls" note="Fitted on training and validation data only; applied to every upload">
          <Rows rows={[
            ['Input quality gate', card.quality_gate ? 'On: size, background, contrast, sharpness and colour must match the training images' : 'Off'],
            ['Out-of-distribution check', card.ood ? `On: feature-space distance above ${card.ood.max_distance.toFixed(1)} is not assessed` : 'Off'],
            ['Calibration', card.calibration ? `Temperature scaling, T = ${card.calibration.temperature.toFixed(3)}` : 'None (scores are not probabilities)'],
            ['Decision threshold', `${card.decision_threshold.toFixed(3)}${card.threshold_version ? ` (${card.threshold_version})` : ''}`],
            ['Abstention band', card.abstention ? `${card.abstention.low.toFixed(3)} to ${card.abstention.high.toFixed(3)}${card.abstention.validation_rate != null ? `, ${(card.abstention.validation_rate * 100).toFixed(1)}% of validation images` : ''}` : 'None'],
            ['Weights checksum', card.weights_sha256 ? <code className="text-xs">{card.weights_sha256.slice(0, 16)}…</code> : '—'],
          ]} />
        </Section>
      )}

      {(card.intended_use || card.limitations.length > 0) && (
        <Section title="Intended use and limitations">
          {card.intended_use && <p className="text-sm">{card.intended_use}</p>}
          <ul className="mt-3 list-disc space-y-1.5 pl-5 text-sm text-muted">{card.limitations.map((l) => <li key={l}>{l}</li>)}</ul>
        </Section>
      )}
    </div>
  );
}

function ModulePerformance({ module }: { module: ModuleInfo }) {
  const { data, error, loading, reload } = useAsync(async () => {
    try { return await api.modelCard(module.key); }
    catch (e) { if (e instanceof ApiError && e.status === 404) return null; throw e; }
  }, [module.key]);

  if (module.stage === 'development' && !data && !loading) {
    return <EmptyState icon={<LineChart className="h-7 w-7" />} title={`${module.title} is in development`}>Performance will be published here after the model is evaluated on a held-out test set.</EmptyState>;
  }
  if (error) return <ErrorState message={error} onRetry={reload} />;
  if (loading) return <Spinner />;
  if (!data) {
    return (
      <EmptyState icon={<LineChart className="h-7 w-7" />} title="No model deployed yet">
        {module.deployment.state === 'error' ? `The model failed to load: ${module.deployment.error}` : 'The model card and evaluation appear here once a model is deployed to the server.'}
      </EmptyState>
    );
  }
  return <CardView card={data} />;
}

export function ModelPerformance() {
  const { modules, modulesError, refreshModules } = usePlatform();
  const [params, setParams] = useSearchParams();
  const selected = (params.get('module') as ModuleKey) || 'malaria';
  const module = modules?.find((m) => m.key === selected);

  return (
    <div>
      <PageHeader title="Model performance" description="Each deployed model's card: how it was trained, how it was evaluated and where it should not be trusted." />
      {modulesError && <ErrorState message={modulesError} onRetry={refreshModules} />}
      {!modules && !modulesError && <Spinner />}
      {modules && (
        <>
          <div className="mb-6 flex flex-wrap gap-2" role="tablist" aria-label="Module">
            {MODULE_ORDER.map((key) => {
              const info = modules.find((m) => m.key === key);
              if (!info) return null;
              const Icon = MODULES[key].icon;
              return (
                <button key={key} role="tab" aria-selected={selected === key} onClick={() => setParams({ module: key }, { replace: true })}
                  className={`flex items-center gap-2.5 rounded border px-3 py-2 text-sm ${selected === key ? 'border-primary bg-primary-soft text-primary' : 'border-line bg-surface hover:bg-raised'}`}>
                  <Icon className="h-4 w-4" /> {MODULES[key].short} <ModuleStatus module={info} />
                </button>
              );
            })}
          </div>
          {module && <ModulePerformance key={module.key} module={module} />}
        </>
      )}
    </div>
  );
}
