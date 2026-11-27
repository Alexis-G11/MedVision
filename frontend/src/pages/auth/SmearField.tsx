import { useMemo } from 'react';

/** A thin-smear field of view seen through an eyepiece, drawn procedurally. A few cells carry ring-stage parasites. */
function rng(seed: number) {
  return () => { seed = (seed * 1664525 + 1013904223) % 4294967296; return seed / 4294967296; };
}

export function SmearField({ className = '' }: { className?: string }) {
  const cells = useMemo(() => {
    const rand = rng(61);
    const out: { x: number; y: number; r: number; rot: number; sx: number; infected: boolean; px: number; py: number }[] = [];
    const step = 46;
    for (let row = 0; row < 12; row++) {
      for (let col = 0; col < 12; col++) {
        if (rand() < 0.12) continue;
        const x = col * step + (row % 2 ? step / 2 : 0) + (rand() - 0.5) * 18;
        const y = row * step * 0.9 + (rand() - 0.5) * 18;
        const d = Math.hypot(x - 260, y - 240);
        if (d > 250) continue;
        out.push({ x, y, r: 17 + rand() * 4, rot: rand() * 180, sx: 0.86 + rand() * 0.14, infected: rand() < 0.07, px: (rand() - 0.5) * 12, py: (rand() - 0.5) * 12 });
      }
    }
    return out;
  }, []);

  return (
    <svg viewBox="0 0 520 480" className={className} role="img" aria-label="Microscope view of red blood cells, a few containing ring-stage parasites">
      <defs>
        <radialGradient id="field" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#FBF3F6" />
          <stop offset="82%" stopColor="#F3E3EA" />
          <stop offset="100%" stopColor="#D9C2CE" />
        </radialGradient>
        <radialGradient id="cell" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#F8DCE6" />
          <stop offset="45%" stopColor="#F4CAD8" />
          <stop offset="100%" stopColor="#E7A9BF" />
        </radialGradient>
        <clipPath id="eyepiece"><circle cx="260" cy="240" r="226" /></clipPath>
      </defs>
      <circle cx="260" cy="240" r="226" fill="url(#field)" />
      <g clipPath="url(#eyepiece)">
        {cells.map((c, i) => (
          <g key={i} transform={`translate(${c.x} ${c.y}) rotate(${c.rot}) scale(1 ${c.sx})`}>
            <circle r={c.r} fill="url(#cell)" stroke="#DB9AB2" strokeWidth="0.8" />
            {c.infected && (
              <g transform={`translate(${c.px} ${c.py})`}>
                <circle r="5.2" fill="none" stroke="#8E2A6B" strokeWidth="1.7" />
                <circle cx="3.6" cy="-3.4" r="1.7" fill="#5A1846" />
              </g>
            )}
          </g>
        ))}
      </g>
      <circle cx="260" cy="240" r="226" fill="none" stroke="#0E1A2B" strokeWidth="10" opacity="0.25" />
    </svg>
  );
}
