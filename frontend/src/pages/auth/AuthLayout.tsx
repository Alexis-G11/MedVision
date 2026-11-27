import { ReactNode } from 'react';
import { BrandMark } from '@/components/layout/BrandMark';
import { SmearField } from './SmearField';

export function AuthLayout({ title, subtitle, children, footer }: { title: string; subtitle?: ReactNode; children: ReactNode; footer?: ReactNode }) {
  return (
    <div className="grid min-h-screen lg:grid-cols-[1.05fr_1fr]">
      <section className="relative hidden flex-col justify-between overflow-hidden bg-[#0E1A2B] px-12 py-10 text-white lg:flex">
        <div className="flex items-center gap-2.5">
          <BrandMark className="h-8 w-8" />
          <span className="font-semibold">MedVision AI</span>
        </div>
        <SmearField className="mx-auto my-6 w-full max-w-[520px] animate-fade-in" />
        <div className="max-w-md">
          <p className="text-xl font-medium leading-snug">Medical imaging models you can inspect, question and document.</p>
          <p className="mt-3 text-sm leading-relaxed text-white/60">
            Malaria microscopy is live. Bone fracture and brain tumor modules are in development. Every output is a research result for qualified review, not a diagnosis.
          </p>
        </div>
      </section>
      <section className="flex items-center justify-center px-5 py-12">
        <div className="w-full max-w-[380px]">
          <div className="mb-8 flex items-center gap-2.5 lg:hidden"><BrandMark className="h-8 w-8" /><span className="font-semibold">MedVision AI</span></div>
          <h1 className="text-2xl font-semibold">{title}</h1>
          {subtitle && <p className="mt-1.5 text-sm text-muted">{subtitle}</p>}
          <div className="mt-7">{children}</div>
          {footer && <div className="mt-6 text-sm text-muted">{footer}</div>}
        </div>
      </section>
    </div>
  );
}

export function FormError({ message }: { message: string | null }) {
  if (!message) return null;
  return <p role="alert" className="rounded border border-danger/25 bg-danger-soft px-3 py-2 text-xs text-danger">{message}</p>;
}
