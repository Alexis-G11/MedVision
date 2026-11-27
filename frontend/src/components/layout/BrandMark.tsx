import { useId } from 'react';

/** MedVision mark: a parasitized red cell (malaria), a brain slice with a lesion (MRI) and a fractured bone (X-ray). */
export function BrandMark({ className = 'h-8 w-8' }: { className?: string }) {
  const clip = `mv-clip-${useId().replace(/:/g, '')}`;
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden="true">
      <rect width="32" height="32" rx="8" fill="#0E1A2B" />
      <clipPath id={clip}><circle cx="16" cy="16" r="12" /></clipPath>
      <g clipPath={`url(#${clip})`}>
        <rect x="4" y="4" width="12" height="24" fill="#F3C9D6" />
        <rect x="16" y="4" width="12" height="24" fill="#9CA4AF" />
        <circle cx="10.4" cy="10.8" r="2.3" fill="none" stroke="#C23B78" strokeWidth="1.4" />
        <circle cx="11.6" cy="9.7" r="0.8" fill="#8E2A6B" />
        <path d="M18.2 18.6 q2.6 0.6 2.2 3.4 M23.6 17 q-2 1.6 -0.4 4" fill="none" stroke="#434A54" strokeWidth="1.1" strokeLinecap="round" />
        <circle cx="22.6" cy="22.4" r="1.7" fill="#FFFFFF" />
      </g>
      <g transform="rotate(45 16 16)">
        <rect x="14.9" y="9" width="2.2" height="14" rx="1" fill="#F4F7FA" />
        <circle cx="14.9" cy="9.4" r="1.45" fill="#F4F7FA" />
        <circle cx="17.1" cy="9.4" r="1.45" fill="#F4F7FA" />
        <circle cx="14.9" cy="22.6" r="1.45" fill="#F4F7FA" />
        <circle cx="17.1" cy="22.6" r="1.45" fill="#F4F7FA" />
        <path d="M14.7 15.6 l0.9 0.9 l0.9 -0.9 l0.9 0.9" fill="none" stroke="#0E1A2B" strokeWidth="0.75" strokeLinejoin="round" />
      </g>
    </svg>
  );
}
