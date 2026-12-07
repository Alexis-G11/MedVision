import { Link } from 'react-router-dom';
import { MODULES } from '@/lib/modules';
import { formatDateTime, formatPercent } from '@/lib/format';
import type { AnalysisSummary } from '@/lib/types';
import { LabelTag, ReviewTag } from '@/components/ui/LabelTag';

export function AnalysisTable({ items, actions }: { items: AnalysisSummary[]; actions?: (a: AnalysisSummary) => React.ReactNode }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[720px] text-sm">
        <thead>
          <tr className="border-b border-line text-left text-xs text-muted">
            <th className="px-4 py-2.5 font-medium">Reference</th>
            <th className="px-4 py-2.5 font-medium">Module</th>
            <th className="px-4 py-2.5 font-medium">Model output</th>
            <th className="px-4 py-2.5 text-right font-medium">Probability</th>
            <th className="px-4 py-2.5 font-medium">Review</th>
            <th className="px-4 py-2.5 font-medium">Date</th>
            {actions && <th className="px-4 py-2.5"><span className="sr-only">Actions</span></th>}
          </tr>
        </thead>
        <tbody>
          {items.map((a) => {
            const Icon = MODULES[a.module]?.icon;
            return (
              <tr key={a.id} className="border-b border-line last:border-0 hover:bg-raised/60">
                <td className="px-4 py-2.5"><Link to={`/results/${a.id}`} className="font-medium text-primary hover:underline">{a.reference}</Link></td>
                <td className="px-4 py-2.5 text-muted"><span className="inline-flex items-center gap-1.5">{Icon && <Icon className="h-3.5 w-3.5" />}{MODULES[a.module]?.short ?? a.module}</span></td>
                <td className="px-4 py-2.5"><LabelTag label={a.predictedLabel} unable={a.outputStatus === 'unable_to_assess'} /></td>
                <td className="px-4 py-2.5 text-right">{formatPercent(a.confidence)}</td>
                <td className="px-4 py-2.5"><ReviewTag status={a.reviewStatus} /></td>
                <td className="whitespace-nowrap px-4 py-2.5 text-muted">{formatDateTime(a.createdAt)}</td>
                {actions && <td className="px-4 py-2.5 text-right">{actions(a)}</td>}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
