import { DragEvent, useRef, useState } from 'react';
import { ImageUp, RefreshCw, X } from 'lucide-react';
import { formatBytes } from '@/lib/format';

export interface SelectedImage { file: File; url: string; width: number; height: number }

const ACCEPT = ['image/png', 'image/jpeg', 'image/bmp', 'image/webp', 'image/tiff'];
const MAX_MB = 20;

function readDimensions(url: string): Promise<{ width: number; height: number }> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve({ width: img.naturalWidth, height: img.naturalHeight });
    img.onerror = () => reject(new Error('This file could not be read as an image.'));
    img.src = url;
  });
}

export function Uploader({ value, onChange, disabled }: { value: SelectedImage | null; onChange: (v: SelectedImage | null) => void; disabled?: boolean }) {
  const input = useRef<HTMLInputElement>(null);
  const [error, setError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);

  const accept = async (file: File) => {
    setError(null);
    if (!ACCEPT.includes(file.type)) { setError('Use a PNG, JPEG, BMP, TIFF or WebP image.'); return; }
    if (file.size > MAX_MB * 1024 * 1024) { setError(`Images must be ${MAX_MB} MB or smaller.`); return; }
    const url = URL.createObjectURL(file);
    try {
      const dims = file.type === 'image/tiff' ? { width: 0, height: 0 } : await readDimensions(url);
      if (value) URL.revokeObjectURL(value.url);
      onChange({ file, url, ...dims });
    } catch (e) {
      URL.revokeObjectURL(url);
      setError(e instanceof Error ? e.message : 'This file could not be read.');
    }
  };

  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    setDragging(false);
    const file = e.dataTransfer.files[0];
    if (file && !disabled) void accept(file);
  };

  const hidden = (
    <input ref={input} type="file" accept={ACCEPT.join(',')} className="hidden" disabled={disabled}
      onChange={(e) => { const f = e.target.files?.[0]; if (f) void accept(f); e.target.value = ''; }} />
  );

  if (value) {
    return (
      <div className="panel overflow-hidden">
        <div className="flex items-center gap-3 px-4 py-3">
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-medium">{value.file.name}</p>
            <p className="text-xs text-muted">{formatBytes(value.file.size)}{value.width ? `, ${value.width} × ${value.height} px` : ''}</p>
          </div>
          <button onClick={() => input.current?.click()} disabled={disabled} className="inline-flex h-8 items-center gap-1.5 rounded px-2 text-xs text-muted hover:bg-raised hover:text-ink disabled:opacity-50"><RefreshCw className="h-3.5 w-3.5" /> Replace</button>
          <button onClick={() => { URL.revokeObjectURL(value.url); onChange(null); }} disabled={disabled} className="inline-flex h-8 items-center gap-1.5 rounded px-2 text-xs text-muted hover:bg-danger-soft hover:text-danger disabled:opacity-50"><X className="h-3.5 w-3.5" /> Remove</button>
        </div>
        {hidden}
        {error && <p role="alert" className="border-t border-line px-4 py-2 text-xs text-danger">{error}</p>}
      </div>
    );
  }

  return (
    <div>
      <button type="button" disabled={disabled} onClick={() => input.current?.click()}
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }} onDragLeave={() => setDragging(false)} onDrop={onDrop}
        className={`flex w-full flex-col items-center rounded-lg border-2 border-dashed px-6 py-10 text-center transition-colors disabled:cursor-not-allowed disabled:opacity-60 ${dragging ? 'border-primary bg-primary-soft' : 'border-line bg-surface hover:border-primary/50'}`}>
        <ImageUp className="h-7 w-7 text-primary" strokeWidth={1.5} />
        <span className="mt-3 text-sm font-medium">Drop a cell image here, or choose a file</span>
        <span className="mt-1 text-xs text-muted">PNG, JPEG, BMP, TIFF or WebP, up to {MAX_MB} MB. Remove patient identifiers first.</span>
      </button>
      {hidden}
      {error && <p role="alert" className="mt-2 text-xs text-danger">{error}</p>}
    </div>
  );
}
