export function BrandMark({ className = 'h-8 w-8' }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden="true">
      <rect width="32" height="32" rx="8" fill="#0E1A2B" />
      <circle cx="16" cy="16" r="9.5" fill="#F3C9D6" />
      <circle cx="16" cy="16" r="4.2" fill="#FBE7EE" />
      <circle cx="20.5" cy="12.5" r="2.6" fill="none" stroke="#C23B78" strokeWidth="1.6" />
      <circle cx="21.6" cy="11.6" r="0.9" fill="#C23B78" />
    </svg>
  );
}
