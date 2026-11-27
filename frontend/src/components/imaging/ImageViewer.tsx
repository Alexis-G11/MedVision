import { PointerEvent, useCallback, useEffect, useRef, useState } from 'react';
import { Contrast, Maximize, Minus, Plus, RotateCcw, SunMedium } from 'lucide-react';

type Mode = 'original' | 'gradcam' | 'compare';

interface Props {
  src: string | null;
  gradcamSrc?: string | null;
  alt: string;
  defaultBackground?: 'dark' | 'light';
  emptyText?: string;
}

const MIN = 0.5;
const MAX = 8;

export function ImageViewer({ src, gradcamSrc, alt, defaultBackground = 'dark', emptyText = 'No image selected' }: Props) {
  const [mode, setMode] = useState<Mode>('original');
  const [zoom, setZoom] = useState(1);
  const [offset, setOffset] = useState({ x: 0, y: 0 });
  const [split, setSplit] = useState(50);
  const [dark, setDark] = useState(defaultBackground === 'dark');
  const [smooth, setSmooth] = useState(true);
  const drag = useRef<{ x: number; y: number } | null>(null);
  const frame = useRef<HTMLDivElement>(null);

  const reset = useCallback(() => { setZoom(1); setOffset({ x: 0, y: 0 }); }, []);
  useEffect(() => { reset(); setMode('original'); }, [src, reset]);
  useEffect(() => { setDark(defaultBackground === 'dark'); }, [defaultBackground]);

  useEffect(() => {
    const el = frame.current;
    if (!el) return;
    const onWheel = (e: WheelEvent) => {
      if (!src) return;
      e.preventDefault();
      setZoom((z) => Math.min(MAX, Math.max(MIN, z * (e.deltaY < 0 ? 1.12 : 1 / 1.12))));
    };
    el.addEventListener('wheel', onWheel, { passive: false });
    return () => el.removeEventListener('wheel', onWheel);
  }, [src]);

  const onDown = (e: PointerEvent) => { if (mode === 'compare') return; drag.current = { x: e.clientX - offset.x, y: e.clientY - offset.y }; (e.target as Element).setPointerCapture?.(e.pointerId); };
  const onMove = (e: PointerEvent) => { if (drag.current) setOffset({ x: e.clientX - drag.current.x, y: e.clientY - drag.current.y }); };
  const onUp = () => { drag.current = null; };

  const transform = { transform: `translate(${offset.x}px, ${offset.y}px) scale(${zoom})`, imageRendering: smooth ? 'auto' : 'pixelated' } as const;
  const tool = 'inline-flex h-8 w-8 items-center justify-center rounded text-white/75 hover:bg-white/10 hover:text-white disabled:opacity-40';
  const modes: { key: Mode; label: string; disabled: boolean }[] = [
    { key: 'original', label: 'Original', disabled: false },
    { key: 'gradcam', label: 'Grad-CAM', disabled: !gradcamSrc },
    { key: 'compare', label: 'Compare', disabled: !gradcamSrc },
  ];

  return (
    <div className="overflow-hidden rounded-lg border border-line">
      <div className="flex flex-wrap items-center gap-1 bg-[#0E1A2B] px-2 py-1.5">
        {gradcamSrc !== undefined && (
          <div className="mr-2 flex rounded bg-white/5 p-0.5" role="tablist" aria-label="View">
            {modes.map((m) => (
              <button key={m.key} role="tab" aria-selected={mode === m.key} disabled={m.disabled || !src} onClick={() => { setMode(m.key); reset(); }}
                className={`rounded-sm px-2.5 py-1 text-xs font-medium disabled:opacity-35 ${mode === m.key ? 'bg-white text-[#0E1A2B]' : 'text-white/75 hover:text-white'}`}>{m.label}</button>
            ))}
          </div>
        )}
        <button className={tool} onClick={() => setZoom((z) => Math.max(MIN, z / 1.25))} disabled={!src} aria-label="Zoom out"><Minus className="h-4 w-4" /></button>
        <span className="w-12 text-center text-xs text-white/75">{Math.round(zoom * 100)}%</span>
        <button className={tool} onClick={() => setZoom((z) => Math.min(MAX, z * 1.25))} disabled={!src} aria-label="Zoom in"><Plus className="h-4 w-4" /></button>
        <button className={tool} onClick={reset} disabled={!src} aria-label="Reset view"><RotateCcw className="h-4 w-4" /></button>
        <div className="ml-auto flex">
          <button className={tool} onClick={() => setSmooth((s) => !s)} disabled={!src} aria-pressed={!smooth} aria-label="Show raw pixels" title="Show raw pixels"><Contrast className="h-4 w-4" /></button>
          <button className={tool} onClick={() => setDark((d) => !d)} aria-label="Toggle background" title="Toggle background"><SunMedium className="h-4 w-4" /></button>
          <button className={tool} onClick={() => frame.current?.requestFullscreen?.()} disabled={!src} aria-label="Full screen"><Maximize className="h-4 w-4" /></button>
        </div>
      </div>
      <div ref={frame} onPointerDown={onDown} onPointerMove={onMove} onPointerUp={onUp} onPointerLeave={onUp}
        className={`relative flex h-[420px] touch-none select-none items-center justify-center overflow-hidden ${dark ? 'bg-[#0B1220]' : 'bg-canvas'} ${src && mode !== 'compare' ? 'cursor-grab active:cursor-grabbing' : ''}`}>
        {!src && <p className={`text-sm ${dark ? 'text-white/50' : 'text-muted'}`}>{emptyText}</p>}
        {src && mode === 'original' && <img src={src} alt={alt} draggable={false} className="max-h-[92%] max-w-[92%] object-contain" style={transform} />}
        {src && mode === 'gradcam' && gradcamSrc && <img src={gradcamSrc} alt={`Grad-CAM overlay for ${alt}`} draggable={false} className="max-h-[92%] max-w-[92%] object-contain" style={transform} />}
        {src && mode === 'compare' && gradcamSrc && (
          <div className="relative h-[92%] w-[92%]">
            <img src={src} alt={alt} draggable={false} className="absolute inset-0 h-full w-full object-contain" style={{ imageRendering: smooth ? 'auto' : 'pixelated' }} />
            <img src={gradcamSrc} alt="" draggable={false} className="absolute inset-0 h-full w-full object-contain" style={{ clipPath: `inset(0 0 0 ${split}%)`, imageRendering: smooth ? 'auto' : 'pixelated' }} />
            <div className="pointer-events-none absolute inset-y-0 w-px bg-white/80" style={{ left: `${split}%` }} />
            <input type="range" min={0} max={100} value={split} onChange={(e) => setSplit(Number(e.target.value))} aria-label="Comparison divider"
              className="absolute inset-x-0 bottom-0 w-full accent-white" />
          </div>
        )}
      </div>
    </div>
  );
}
