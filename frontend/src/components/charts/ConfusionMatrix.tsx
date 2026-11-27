export function ConfusionMatrix({ labels, matrix }: { labels: string[]; matrix: number[][] }) {
  const max = Math.max(1, ...matrix.flat());
  return (
    <div className="overflow-x-auto">
      <table className="text-sm">
        <thead>
          <tr>
            <th className="p-2 text-left text-2xs font-medium text-muted">Actual ↓ / Predicted →</th>
            {labels.map((l) => <th key={l} className="p-2 text-xs font-medium">{l}</th>)}
          </tr>
        </thead>
        <tbody>
          {matrix.map((row, i) => {
            const total = row.reduce((a, b) => a + b, 0) || 1;
            return (
              <tr key={labels[i]}>
                <th className="p-2 text-left text-xs font-medium">{labels[i]}</th>
                {row.map((v, j) => (
                  <td key={j} className="p-1">
                    <div className="flex h-16 w-28 flex-col items-center justify-center rounded"
                      style={{ background: `rgb(var(${i === j ? '--primary' : '--eosin'}) / ${0.08 + (v / max) * 0.5})` }}>
                      <span className="text-base font-semibold">{v.toLocaleString()}</span>
                      <span className="text-2xs text-muted">{((v / total) * 100).toFixed(1)}% of row</span>
                    </div>
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
