import { useMemo } from 'react';

/** Procedural illustrations for the three imaging modalities. Drawn, not photographed: no patient data. */

function rng(seed: number) {
  return () => { seed = (seed * 1664525 + 1013904223) % 4294967296; return seed / 4294967296; };
}

/** Thin blood smear through an eyepiece; a few cells carry ring-stage parasites. */
export function SmearView({ className = '' }: { className?: string }) {
  const cells = useMemo(() => {
    const rand = rng(61);
    const out: { x: number; y: number; r: number; rot: number; sx: number; infected: boolean; px: number; py: number }[] = [];
    for (let row = 0; row < 9; row++) {
      for (let col = 0; col < 9; col++) {
        if (rand() < 0.1) continue;
        const x = col * 26 + (row % 2 ? 13 : 0) + (rand() - 0.5) * 9;
        const y = row * 24 + (rand() - 0.5) * 9;
        if (Math.hypot(x - 100, y - 100) > 98) continue;
        out.push({ x, y, r: 10 + rand() * 2.2, rot: rand() * 180, sx: 0.86 + rand() * 0.14, infected: rand() < 0.14, px: (rand() - 0.5) * 6, py: (rand() - 0.5) * 6 });
      }
    }
    return out;
  }, []);
  return (
    <svg viewBox="0 0 200 200" className={className} role="img" aria-label="Illustration of a thin blood smear with ring-stage malaria parasites">
      <defs>
        <radialGradient id="mv-field" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#FBF3F6" /><stop offset="85%" stopColor="#F3E3EA" /><stop offset="100%" stopColor="#D9C2CE" />
        </radialGradient>
        <radialGradient id="mv-cell" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#F8DCE6" /><stop offset="45%" stopColor="#F4CAD8" /><stop offset="100%" stopColor="#E7A9BF" />
        </radialGradient>
        <clipPath id="mv-eye"><circle cx="100" cy="100" r="92" /></clipPath>
      </defs>
      <circle cx="100" cy="100" r="92" fill="url(#mv-field)" />
      <g clipPath="url(#mv-eye)">
        {cells.map((c, i) => (
          <g key={i} transform={`translate(${c.x} ${c.y}) rotate(${c.rot}) scale(1 ${c.sx})`}>
            <circle r={c.r} fill="url(#mv-cell)" stroke="#DB9AB2" strokeWidth="0.5" />
            {c.infected && (
              <g transform={`translate(${c.px} ${c.py})`}>
                <circle r="3.1" fill="none" stroke="#8E2A6B" strokeWidth="1.1" />
                <circle cx="2.2" cy="-2" r="1" fill="#5A1846" />
              </g>
            )}
          </g>
        ))}
      </g>
    </svg>
  );
}

/** Forearm radiograph: radius and ulna, with a transverse fracture line in the radius. */
export function XRayView({ className = '' }: { className?: string }) {
  return (
    <svg viewBox="0 0 200 200" className={className} role="img" aria-label="Illustration of a forearm X-ray with a fracture line">
      <defs>
        <radialGradient id="xr-bg" cx="50%" cy="45%" r="70%">
          <stop offset="0%" stopColor="#1B2433" /><stop offset="100%" stopColor="#05080D" />
        </radialGradient>
        <linearGradient id="xr-bone" x1="0" x2="1">
          <stop offset="0%" stopColor="#8E99A8" /><stop offset="30%" stopColor="#E9EEF3" /><stop offset="70%" stopColor="#E9EEF3" /><stop offset="100%" stopColor="#8E99A8" />
        </linearGradient>
        <linearGradient id="xr-marrow" x1="0" x2="1">
          <stop offset="0%" stopColor="#A9B4C1" /><stop offset="50%" stopColor="#C7D0DA" /><stop offset="100%" stopColor="#A9B4C1" />
        </linearGradient>
        <filter id="xr-soft"><feGaussianBlur stdDeviation="1.2" /></filter>
      </defs>
      <rect width="200" height="200" rx="0" fill="url(#xr-bg)" />
      {/* soft tissue */}
      <path d="M58 -5 C 46 60, 44 140, 56 205 L 148 205 C 158 140, 156 60, 144 -5 Z" fill="#2B3647" opacity="0.75" filter="url(#xr-soft)" />
      {/* ulna */}
      <g transform="rotate(-4 120 100)">
        <rect x="111" y="-6" width="19" height="212" rx="9" fill="url(#xr-bone)" />
        <rect x="117" y="10" width="7" height="180" rx="3.5" fill="url(#xr-marrow)" opacity="0.7" />
      </g>
      {/* radius: two fragments separated by a thin jagged fracture line, distal fragment slightly angulated */}
      <g transform="rotate(5 80 100)">
        <path d="M70 -6 h22 v104 l-4 2 l-5 -3 l-4 3 l-5 -2 l-4 2 Z" fill="url(#xr-bone)" />
        <rect x="77" y="8" width="8" height="84" rx="4" fill="url(#xr-marrow)" opacity="0.7" />
        <g transform="rotate(-6 81 104)">
          <path d="M70 107 l4 -2 l5 2 l4 -3 l5 3 l4 -2 v105 h-22 Z" fill="url(#xr-bone)" />
          <rect x="77" y="116" width="8" height="84" rx="4" fill="url(#xr-marrow)" opacity="0.7" />
        </g>
      </g>
      <circle cx="81" cy="104" r="20" fill="none" stroke="#F0B44C" strokeWidth="1.3" strokeDasharray="3 3" opacity="0.9" />
    </svg>
  );
}

/** Axial brain MRI slice (T1-like) with ventricles and a bright focal lesion. */
export function MriView({ className = '' }: { className?: string }) {
  const { cortex, sulci } = useMemo(() => {
    const rand = rng(11);
    const pt = (a: number, r: number) => [100 + Math.cos(a) * r * 0.8, 100 + Math.sin(a) * r] as const;
    const pts: string[] = [];
    for (let i = 0; i <= 180; i++) {
      const a = (i / 180) * Math.PI * 2;
      const r = 78 + Math.sin(a * 17) * 2.6 + Math.sin(a * 5 + 1) * 1.4;
      const [x, y] = pt(a, r);
      pts.push(`${i ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)}`);
    }
    const lines: string[] = [];
    for (let i = 0; i < 34; i++) {
      const a = (i / 34) * Math.PI * 2 + (rand() - 0.5) * 0.1;
      const depth = 12 + rand() * 14;
      const bend = (rand() - 0.5) * 0.35;
      const [x1, y1] = pt(a, 77);
      const [cx, cy] = pt(a + bend, 77 - depth * 0.55);
      const [x2, y2] = pt(a + bend * 1.6, 77 - depth);
      lines.push(`M${x1.toFixed(1)} ${y1.toFixed(1)} Q${cx.toFixed(1)} ${cy.toFixed(1)} ${x2.toFixed(1)} ${y2.toFixed(1)}`);
    }
    return { cortex: pts.join(' ') + ' Z', sulci: lines };
  }, []);
  return (
    <svg viewBox="0 0 200 200" className={className} role="img" aria-label="Illustration of an axial brain MRI slice with a focal lesion">
      <defs>
        <radialGradient id="mr-white" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#C9CED5" /><stop offset="75%" stopColor="#AEB4BC" /><stop offset="100%" stopColor="#8D949D" />
        </radialGradient>
        <radialGradient id="mr-lesion" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#FFFFFF" /><stop offset="55%" stopColor="#EEF0F2" /><stop offset="100%" stopColor="#EEF0F2" stopOpacity="0" />
        </radialGradient>
        <filter id="mr-blur"><feGaussianBlur stdDeviation="0.7" /></filter>
        <clipPath id="mr-clip"><path d={cortex} /></clipPath>
      </defs>
      <rect width="200" height="200" fill="#06080B" />
      <ellipse cx="100" cy="100" rx="72" ry="90" fill="none" stroke="#C9CDD3" strokeWidth="5" opacity="0.8" />
      <ellipse cx="100" cy="100" rx="67" ry="85" fill="#15191F" />
      <path d={cortex} fill="#6E7580" />
      <g clipPath="url(#mr-clip)" filter="url(#mr-blur)">
        <ellipse cx="100" cy="100" rx="52" ry="66" fill="url(#mr-white)" />
        {sulci.map((d, i) => <path key={i} d={d} stroke="#23272E" strokeWidth="1.8" fill="none" strokeLinecap="round" />)}
        <path d="M100 18 L100 182" stroke="#23272E" strokeWidth="2.4" />
        <path d="M99 80 C 89 76, 84 88, 89 103 C 93 111, 98 107, 99 99 Z" fill="#1A1D22" />
        <path d="M101 80 C 111 76, 116 88, 111 103 C 107 111, 102 107, 101 99 Z" fill="#1A1D22" />
        <ellipse cx="128" cy="74" rx="12" ry="10" fill="url(#mr-lesion)" />
      </g>
      <circle cx="128" cy="74" r="18" fill="none" stroke="#F0B44C" strokeWidth="1.3" strokeDasharray="3 3" opacity="0.9" />
    </svg>
  );
}
