import type { LucideIcon } from 'lucide-react';
import { Hammer } from 'lucide-react';

interface PlaceholderPageProps {
  title: string;
  phase: number;
}

/** Generic page for modules that arrive in later phases. */
export function PlaceholderPage({ title, phase }: PlaceholderPageProps) {
  return (
    <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
      <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-slate-100">
        <Hammer className="h-6 w-6 text-slate-400" />
      </div>
      <h2 className="mt-4 text-base font-semibold text-slate-900">{title}</h2>
      <p className="mt-1 text-sm text-slate-500">
        This module is delivered in Phase {phase} of the development plan.
      </p>
      <p className="mt-4 text-xs text-slate-400">
        Nothing is implemented here yet — placeholders are never presented as working features.
      </p>
    </div>
  );
}

export function pageFor(path: string): { title: string; phase: number } {
  // Imported lazily by App to keep this file small; default fallback below.
  return { title: path, phase: 0 };
}

export type { LucideIcon };
