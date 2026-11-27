import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';

type Point = { epoch: number; train_loss: number | null; val_loss: number | null; train_accuracy: number | null; val_accuracy: number | null };

export function TrainingCurves({ history, metric }: { history: Point[]; metric: 'loss' | 'accuracy' }) {
  const train = metric === 'loss' ? 'train_loss' : 'train_accuracy';
  const val = metric === 'loss' ? 'val_loss' : 'val_accuracy';
  return (
    <div className="h-60">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={history} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
          <CartesianGrid stroke="rgb(var(--line))" vertical={false} />
          <XAxis dataKey="epoch" tickLine={false} axisLine={false} tick={{ fontSize: 11, fill: 'rgb(var(--muted))' }} label={{ value: 'Epoch', position: 'insideBottomRight', offset: -2, fontSize: 11, fill: 'rgb(var(--muted))' }} />
          <YAxis tickLine={false} axisLine={false} tick={{ fontSize: 11, fill: 'rgb(var(--muted))' }} domain={metric === 'accuracy' ? ['auto', 1] : [0, 'auto']} />
          <Tooltip contentStyle={{ background: 'rgb(var(--surface))', border: '1px solid rgb(var(--line))', borderRadius: 6, fontSize: 12 }} />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          <Line type="monotone" dataKey={train} name="Training" stroke="rgb(var(--primary))" strokeWidth={2} dot={false} connectNulls />
          <Line type="monotone" dataKey={val} name="Validation" stroke="rgb(var(--eosin))" strokeWidth={2} dot={false} connectNulls />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
