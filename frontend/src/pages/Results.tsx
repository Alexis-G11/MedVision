import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, CircleSlash, Download, FlaskConical, Sparkles, Trash2 } from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { useAsync } from '@/hooks/useAsync';
import { useAuth } from '@/context/AuthContext';
import { usePlatform } from '@/context/PlatformContext';
import { useToast } from '@/context/ToastContext';
import { formatBytes, formatDateTime, formatPercent } from '@/lib/format';
import { labelTone, moduleTitle } from '@/lib/modules';
import type { Analysis, ReviewStatus } from '@/lib/types';
import { Button } from '@/components/ui/Button';
import { ConfirmDialog } from '@/components/ui/Dialog';
import { ErrorState, Spinner } from '@/components/ui/Feedback';
import { ReviewTag } from '@/components/ui/LabelTag';
import { ImageViewer } from '@/components/imaging/ImageViewer';
import { NotFound } from './NotFound';

function Probabilities({ analysis }: { analysis: Analysis }) {
  return (
    <div className="space-y-3">
      {analysis.probabilities.map((p) => {
        const tone = labelTone(p.label);
        const bar = tone === 'positive' ? 'bg-eosin' : tone === 'negative' ? 'bg-viable' : 'bg-primary';
        return (
          <div key={p.label}>
            <div className="flex justify-between text-sm"><span>{p.label}</span><span className="font-medium">{formatPercent(p.probability, 2)}</span></div>
            <div className="relative mt-1.5 h-2.5 rounded-full bg-raised">
              <div className={`h-2.5 rounded-full ${bar}`} style={{ width: `${p.probability * 100}%` }} />
              {analysis.threshold !== null && tone === 'positive' && (
                <div className="absolute -top-1 h-[18px] w-px bg-ink" style={{ left: `${analysis.threshold * 100}%` }} title={`Decision threshold ${analysis.threshold}`} />
              )}
            </div>
          </div>
        );
      })}
      {analysis.threshold !== null && (
        <p className="text-xs text-muted">The vertical mark shows the decision threshold ({analysis.threshold.toFixed(3)}), chosen on validation data to meet a sensitivity target. A positive label is returned when the score reaches it.</p>
      )}
    </div>
  );
}

const REVIEW_OPTIONS: { value: ReviewStatus; label: string }[] = [
  { value: 'agree', label: 'Agree' },
  { value: 'disagree', label: 'Disagree' },
  { value: 'uncertain', label: 'Uncertain' },
];

function ReviewPanel({ analysis, onSaved }: { analysis: Analysis; onSaved: (a: Analysis) => void }) {
  const toast = useToast();
  const [status, setStatus] = useState<ReviewStatus>(analysis.reviewStatus);
  const [comment, setComment] = useState(analysis.reviewerComment ?? '');
  const [notes, setNotes] = useState(analysis.notes ?? '');
  const [saving, setSaving] = useState(false);
  const dirty = status !== analysis.reviewStatus || comment !== (analysis.reviewerComment ?? '') || notes !== (analysis.notes ?? '');

  const save = async () => {
    setSaving(true);
    try {
      onSaved(await api.updateAnalysis(analysis.id, { reviewStatus: status, reviewerComment: comment.trim() || null, notes: notes.trim() || null }));
      toast.success('Review saved.');
    } catch (e) { toast.error(e instanceof Error ? e.message : 'The review could not be saved.'); }
    finally { setSaving(false); }
  };

  return (
    <section className="panel p-5">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-semibold">Your review</h2>
        <ReviewTag status={analysis.reviewStatus} />
      </div>
      <p className="mt-1 text-xs text-muted">Record whether you agree with the model after looking at the image yourself.</p>
      <div className="mt-3 grid grid-cols-3 gap-1.5" role="radiogroup" aria-label="Review decision">
        {REVIEW_OPTIONS.map((o) => (
          <button key={o.value} role="radio" aria-checked={status === o.value} onClick={() => setStatus(status === o.value ? 'unreviewed' : o.value)}
            className={`h-9 rounded border text-sm transition-colors ${status === o.value ? 'border-primary bg-primary-soft font-medium text-primary' : 'border-line hover:bg-raised'}`}>
            {o.label}
          </button>
        ))}
      </div>
      <label htmlFor="comment" className="label mt-4">Reviewer comment</label>
      <textarea id="comment" rows={3} maxLength={2000} className="input" value={comment} onChange={(e) => setComment(e.target.value)} placeholder="What you saw in the image" />
      <label htmlFor="notes" className="label mt-3">Notes</label>
      <textarea id="notes" rows={2} maxLength={2000} className="input" value={notes} onChange={(e) => setNotes(e.target.value)} />
      <div className="mt-3 flex justify-end"><Button size="sm" onClick={save} loading={saving} disabled={!dirty}>Save review</Button></div>
    </section>
  );
}

export function Results() {
  const { id = '' } = useParams();
  const navigate = useNavigate();
  const toast = useToast();
  const { profile } = useAuth();
  const { assistantEnabled, openAssistant } = usePlatform();
  const { data, error, loading, reload, setData } = useAsync(async () => {
    try { return await api.analysis(id); }
    catch (e) { if (e instanceof ApiError && e.status === 404) return null; throw e; }
  }, [id]);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [downloading, setDownloading] = useState(false);

  if (error) return <ErrorState message={error} onRetry={reload} />;
  if (loading && !data) return <Spinner label="Loading analysis" />;
  if (!data) return <NotFound />;
  const a = data;

  const remove = async () => {
    setDeleting(true);
    try { await api.deleteAnalysis(a.id); toast.success(`${a.reference} deleted.`); navigate('/history'); }
    catch (e) { toast.error(e instanceof Error ? e.message : 'The analysis could not be deleted.'); setDeleting(false); setConfirmDelete(false); }
  };

  const download = async () => {
    setDownloading(true);
    try { await api.downloadReport(a.id, a.reference); }
    catch (e) { toast.error(e instanceof Error ? e.message : 'The report could not be generated.'); }
    finally { setDownloading(false); }
  };

  const tone = labelTone(a.predictedLabel);

  return (
    <div>
      <Link to="/history" className="mb-4 inline-flex items-center gap-1.5 text-sm text-muted hover:text-ink"><ArrowLeft className="h-4 w-4" /> Analysis history</Link>
      <header className="mb-6 flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <p className="text-sm text-muted">{moduleTitle(a.module)}, analysed {formatDateTime(a.createdAt)}</p>
          <h1 className="mt-0.5 text-2xl font-semibold">{a.reference}</h1>
        </div>
        <div className="flex flex-wrap gap-2">
          {assistantEnabled && <Button variant="secondary" onClick={() => openAssistant(a.id)}><Sparkles className="h-4 w-4" /> Discuss with assistant</Button>}
          <Button variant="secondary" onClick={download} loading={downloading}>{!downloading && <Download className="h-4 w-4" />} PDF report</Button>
          <Button variant="ghost" onClick={() => setConfirmDelete(true)} aria-label="Delete analysis"><Trash2 className="h-4 w-4" /></Button>
        </div>
      </header>

      <div className="mb-5 flex items-start gap-2.5 rounded border border-caution/30 bg-caution-soft px-3.5 py-2.5 text-xs leading-relaxed text-caution" role="note">
        <FlaskConical className="mt-px h-4 w-4 shrink-0" />
        <span><strong>Research use only.</strong> This output is from a research model that is not clinically validated. It must not be used to diagnose, treat or exclude disease.</span>
      </div>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
        <div className="space-y-4">
          <ImageViewer src={a.imageUrl} gradcamSrc={a.gradcamUrl} alt={`Submitted image ${a.reference}`}
            defaultBackground={profile?.preferences.viewerBackground ?? 'dark'} emptyText="The stored image is unavailable" />
          {a.gradcamUrl && (
            <p className="text-xs leading-relaxed text-muted">
              Grad-CAM highlights the regions that most influenced this output. It shows where the model looked, not whether it was right. Check that highlighted areas correspond to parasite structures rather than cell edges or background.
            </p>
          )}
        </div>

        <div className="space-y-4">
          {a.outputStatus === 'unable_to_assess' ? (
            <section className="panel border-caution/40 p-5" aria-live="polite">
              <h2 className="text-sm font-semibold">Model output</h2>
              <p className="mt-2 flex items-center gap-2 text-2xl font-semibold tracking-tight text-caution"><CircleSlash className="h-6 w-6" /> Unable to assess</p>
              <p className="mt-1 text-sm text-muted">The model was not allowed to give a result for this image. This is not a negative result.</p>
              <ul className="mt-4 list-disc space-y-1.5 pl-5 text-sm">
                {(a.statusReasons.length ? a.statusReasons : ['The image is outside the conditions the model was validated for.']).map((r) => <li key={r}>{r}</li>)}
              </ul>
              <p className="mt-4 rounded border border-line bg-raised px-3 py-2 text-xs leading-relaxed text-muted">
                Next step: upload a suitable image ({a.objectAssessed ?? 'as described on the module page'}) or follow the standard laboratory procedure.
              </p>
            </section>
          ) : (
            <section className="panel p-5">
              <h2 className="text-sm font-semibold">Model output</h2>
              {a.objectAssessed && <p className="mt-0.5 text-xs text-muted">Object assessed: {a.objectAssessed}</p>}
              <p className={`mt-2 text-3xl font-semibold tracking-tight ${tone === 'positive' ? 'text-eosin' : tone === 'negative' ? 'text-viable' : 'text-primary'}`}>{a.predictedLabel ?? '—'}</p>
              {a.resultText && <p className="mt-1 text-sm">{a.resultText}</p>}
              <p className="mt-2 text-sm text-muted">
                {a.scoreKind === 'calibrated_probability'
                  ? <>Calibrated probability {formatPercent(a.confidence, 1)}. Calibrated on validation data; it still is not diagnostic certainty.</>
                  : <>Model score {formatPercent(a.confidence, 1)}. This score is not calibrated and should not be read as a probability.</>}
              </p>
              <div className="mt-5"><Probabilities analysis={a} /></div>
            </section>
          )}

          <ReviewPanel analysis={a} onSaved={(next) => setData(next)} />

          <section className="panel p-5">
            <h2 className="text-sm font-semibold">Details</h2>
            <dl className="mt-3 space-y-2.5 text-sm">
              {[
                ['Model', `${a.modelName ?? '—'} v${a.modelVersion ?? '—'}`],
                ...(a.modelCardVersions.preprocessing ? [['Preprocessing version', a.modelCardVersions.preprocessing]] : []),
                ...(a.modelCardVersions.threshold ? [['Threshold version', a.modelCardVersions.threshold]] : []),
                ['Processing time', a.processingMs !== null ? `${a.processingMs} ms` : '—'],
                ['Image', a.image ? `${a.image.name}, ${a.image.width} × ${a.image.height} px, ${formatBytes(a.image.size)}` : '—'],
                ...Object.entries(a.preprocessing).map(([k, v]) => [k === 'colorMode' ? 'Colour mode' : k.charAt(0).toUpperCase() + k.slice(1), v]),
              ].map(([k, v]) => (
                <div key={k} className="grid grid-cols-[120px_1fr] gap-3"><dt className="text-muted">{k}</dt><dd className="break-words">{v}</dd></div>
              ))}
            </dl>
          </section>
        </div>
      </div>

      <ConfirmDialog open={confirmDelete} title={`Delete ${a.reference}?`} confirmLabel="Delete analysis" tone="danger" busy={deleting}
        onConfirm={remove} onClose={() => setConfirmDelete(false)}>
        The result, the stored image and its Grad-CAM overlay are removed permanently.
      </ConfirmDialog>
    </div>
  );
}
