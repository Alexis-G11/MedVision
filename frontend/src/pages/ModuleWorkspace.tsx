import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { CheckCircle2, CircleAlert, Files, Image as ImageIcon, Loader2, Play, ServerCog } from 'lucide-react';
import { api } from '@/lib/api';
import { useAuth } from '@/context/AuthContext';
import { useToast } from '@/context/ToastContext';
import { formatPercent } from '@/lib/format';
import type { ModuleInfo } from '@/lib/types';
import { PageHeader } from '@/components/ui/PageHeader';
import { ModuleStatus } from '@/components/ui/ModuleStatus';
import { Button } from '@/components/ui/Button';
import { Notice } from '@/components/ui/Feedback';
import { LabelTag } from '@/components/ui/LabelTag';
import { Uploader, SelectedImage } from '@/components/imaging/Uploader';
import { ImageViewer } from '@/components/imaging/ImageViewer';

type Mode = 'single' | 'batch';
interface BatchItem { file: File; state: 'queued' | 'running' | 'done' | 'failed'; resultId?: string; label?: string | null; confidence?: number | null; error?: string }
const BATCH_LIMIT = 50;

function ModelPanel({ module }: { module: ModuleInfo }) {
  const m = module.model;
  return (
    <section className="panel p-5">
      <h2 className="text-sm font-semibold">Model</h2>
      {m ? (
        <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
          <div><dt className="text-xs text-muted">Name</dt><dd>{m.name}</dd></div>
          <div><dt className="text-xs text-muted">Version</dt><dd>{m.version}</dd></div>
          <div><dt className="text-xs text-muted">Input size</dt><dd>{m.inputSize[1]} × {m.inputSize[0]} px</dd></div>
          <div><dt className="text-xs text-muted">Decision threshold</dt><dd>{m.decisionThreshold ?? 'Highest probability'}</dd></div>
          <div className="col-span-2"><dt className="text-xs text-muted">Outputs</dt><dd className="mt-1 flex flex-wrap gap-1.5">{m.labels.map((l) => <LabelTag key={l} label={l} />)}</dd></div>
          <div className="col-span-2"><dt className="text-xs text-muted">Explanation</dt><dd>{m.supportsGradcam ? 'Grad-CAM overlay included' : 'Not available for this model'}</dd></div>
          {m.safetyControls && m.safetyControls.length > 0 && (
            <div className="col-span-2"><dt className="text-xs text-muted">Safety controls</dt>
              <dd><ul className="mt-1 list-disc space-y-1 pl-4 text-xs leading-relaxed">{m.safetyControls.map((c) => <li key={c}>{c}</li>)}</ul></dd>
            </div>
          )}
        </dl>
      ) : (
        <p className="mt-2 text-sm text-muted">
          {module.deployment.state === 'error'
            ? `The model failed to load on the server: ${module.deployment.error}`
            : 'No model is deployed on the server for this module yet. Uploads are disabled until it is.'}
        </p>
      )}
      <Link to="/models" className="mt-4 inline-block text-xs font-medium text-primary hover:underline">See evaluation and model card</Link>
    </section>
  );
}

export function ModuleWorkspace({ module }: { module: ModuleInfo }) {
  const navigate = useNavigate();
  const toast = useToast();
  const { profile } = useAuth();
  const [mode, setMode] = useState<Mode>('single');
  const [image, setImage] = useState<SelectedImage | null>(null);
  const [notes, setNotes] = useState('');
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [batch, setBatch] = useState<BatchItem[]>([]);
  const batchInput = useRef<HTMLInputElement>(null);
  const ready = module.deployment.state === 'deployed';
  const imageRef = useRef(image);
  imageRef.current = image;
  useEffect(() => () => { if (imageRef.current) URL.revokeObjectURL(imageRef.current.url); }, []);

  const runSingle = async () => {
    if (!image) return;
    setRunning(true);
    setError(null);
    try {
      const result = await api.createAnalysis(module.key, image.file, notes);
      window.dispatchEvent(new Event('medvision:analysis-created'));
      navigate(`/results/${result.id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'The analysis could not be completed.');
      setRunning(false);
    }
  };

  const addBatch = (files: FileList | null) => {
    if (!files) return;
    const incoming = Array.from(files).filter((f) => f.type.startsWith('image/'));
    setBatch((b) => [...b.filter((i) => i.state !== 'done'), ...incoming.map((file) => ({ file, state: 'queued' as const }))].slice(0, BATCH_LIMIT));
  };

  const runBatch = async () => {
    setRunning(true);
    let ok = 0;
    for (let i = 0; i < batch.length; i++) {
      if (batch[i].state === 'done') continue;
      setBatch((b) => b.map((item, j) => (j === i ? { ...item, state: 'running' } : item)));
      try {
        const r = await api.createAnalysis(module.key, batch[i].file, notes);
        ok++;
        setBatch((b) => b.map((item, j) => (j === i ? { ...item, state: 'done', resultId: r.id, label: r.predictedLabel, confidence: r.confidence } : item)));
      } catch (e) {
        setBatch((b) => b.map((item, j) => (j === i ? { ...item, state: 'failed', error: e instanceof Error ? e.message : 'Failed' } : item)));
        if (e instanceof Error && /Too many requests/.test(e.message)) break;
      }
    }
    setRunning(false);
    window.dispatchEvent(new Event('medvision:analysis-created'));
    if (ok) toast.success(`${ok} ${ok === 1 ? 'analysis' : 'analyses'} completed.`);
  };

  const tab = (key: Mode, label: string, Icon: typeof ImageIcon) => (
    <button role="tab" aria-selected={mode === key} onClick={() => setMode(key)} disabled={running}
      className={`inline-flex items-center gap-1.5 rounded-sm px-3 py-1.5 text-sm ${mode === key ? 'bg-surface font-medium shadow-sm' : 'text-muted hover:text-ink'}`}>
      <Icon className="h-4 w-4" /> {label}
    </button>
  );

  return (
    <div>
      <PageHeader title={module.title} meta={<ModuleStatus module={module} detailed />} description={`${module.modality}. ${module.description}`} />

      {!ready && (
        <div className="mb-6">
          <Notice tone={module.deployment.state === 'error' ? 'danger' : 'caution'} icon={<ServerCog className="mt-px h-4 w-4 shrink-0" />}>
            {module.deployment.state === 'error'
              ? <>The server could not load this module's model. Analyses are paused until it is fixed. Details: {module.deployment.error}</>
              : <>This module's model hasn't been deployed on the server yet, so analyses can't run. Once the model card and weights are deployed, this page enables uploads automatically.</>}
          </Notice>
        </div>
      )}

      <div className="mb-4 inline-flex rounded bg-raised p-1" role="tablist" aria-label="Upload mode">
        {tab('single', 'Single image', ImageIcon)}
        {tab('batch', 'Batch', Files)}
      </div>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.35fr)]">
        <div className="space-y-4">
          {mode === 'single' ? (
            <Uploader value={image} onChange={(v) => { setImage(v); setError(null); }} disabled={running || !ready} />
          ) : (
            <section className="panel">
              <div className="flex items-center justify-between gap-3 border-b border-line px-4 py-3">
                <p className="text-sm"><span className="font-medium">{batch.length}</span> <span className="text-muted">of {BATCH_LIMIT} images queued</span></p>
                <div className="flex gap-2">
                  {batch.length > 0 && <Button variant="ghost" size="sm" disabled={running} onClick={() => setBatch([])}>Clear</Button>}
                  <Button variant="secondary" size="sm" disabled={running || !ready} onClick={() => batchInput.current?.click()}>Add images</Button>
                </div>
                <input ref={batchInput} type="file" multiple accept="image/png,image/jpeg,image/bmp,image/webp,image/tiff" className="hidden"
                  onChange={(e) => { addBatch(e.target.files); e.target.value = ''; }} />
              </div>
              <ul className="max-h-80 overflow-y-auto">
                {batch.length === 0 && <li className="px-4 py-8 text-center text-sm text-muted">Add up to {BATCH_LIMIT} cell images. They run one after another and each gets its own result.</li>}
                {batch.map((item, i) => (
                  <li key={`${item.file.name}-${i}`} className="flex items-center gap-3 border-b border-line px-4 py-2 text-sm last:border-0">
                    {item.state === 'running' && <Loader2 className="h-4 w-4 animate-spin text-primary" />}
                    {item.state === 'done' && <CheckCircle2 className="h-4 w-4 text-viable" />}
                    {item.state === 'failed' && <CircleAlert className="h-4 w-4 text-danger" />}
                    {item.state === 'queued' && <span className="h-4 w-4 rounded-full border border-line" />}
                    <span className="min-w-0 flex-1 truncate">{item.file.name}</span>
                    {item.state === 'done' && item.resultId && (
                      <Link to={`/results/${item.resultId}`} className="flex items-center gap-2"><LabelTag label={item.label ?? null} /><span className="text-xs text-muted">{formatPercent(item.confidence)}</span></Link>
                    )}
                    {item.state === 'failed' && <span className="max-w-[45%] truncate text-xs text-danger" title={item.error}>{item.error}</span>}
                  </li>
                ))}
              </ul>
            </section>
          )}

          <div>
            <label htmlFor="notes" className="label">Notes <span className="font-normal">(optional, saved with {mode === 'batch' ? 'each result' : 'the result'})</span></label>
            <textarea id="notes" rows={2} maxLength={2000} className="input" placeholder="Slide or specimen reference, stain, microscope"
              value={notes} onChange={(e) => setNotes(e.target.value)} disabled={running || !ready} />
          </div>

          {mode === 'single' ? (
            <Button className="w-full" onClick={runSingle} loading={running} disabled={!image || !ready}>{!running && <Play className="h-4 w-4" />} {running ? 'Analysing' : 'Run analysis'}</Button>
          ) : (
            <Button className="w-full" onClick={runBatch} loading={running} disabled={!ready || !batch.some((b) => b.state !== 'done')}>
              {!running && <Play className="h-4 w-4" />} {running ? 'Running batch' : `Run ${batch.filter((b) => b.state !== 'done').length || ''} analyses`}
            </Button>
          )}
          {error && <p role="alert" className="rounded border border-danger/25 bg-danger-soft px-3 py-2 text-xs text-danger">{error}</p>}

          {module.key === 'malaria' && (
            <section className="panel p-5">
              <h2 className="text-sm font-semibold">Accepted input</h2>
              <ul className="mt-2 list-disc space-y-1.5 pl-5 text-xs leading-relaxed text-muted">
                <li><span className="text-ink">One segmented red blood cell</span> from a Giemsa-stained thin smear, cropped on a dark background like the NIH cell images.</li>
                <li>Not a whole slide, a field of view, or a thick smear. These are refused or will not give meaningful output.</li>
                <li>PNG is preferred. Heavily compressed, blurred or differently stained images may return "Unable to assess".</li>
                <li>A result describes this one cell. It is never a patient diagnosis and never excludes malaria.</li>
              </ul>
            </section>
          )}

          <ModelPanel module={module} />
          <p className="text-xs leading-relaxed text-muted">
            Results are research outputs for qualified review, not diagnoses. Do not upload images containing names, record numbers or other patient identifiers.
          </p>
        </div>

        <div className="lg:sticky lg:top-20 lg:self-start">
          <ImageViewer src={mode === 'single' ? image?.url ?? null : null} alt={image?.file.name ?? 'Selected image'}
            defaultBackground={profile?.preferences.viewerBackground ?? 'dark'}
            emptyText={mode === 'batch' ? 'Batch results appear in the list on the left' : 'Choose an image to preview it here'} />
        </div>
      </div>
    </div>
  );
}
