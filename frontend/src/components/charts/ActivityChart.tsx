import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';

export function ActivityChart({ data }: { data: { date: string; count: number }[] }) {
  const rows = data.map((d) => ({ ...d, day: new Date(`${d.date}T00:00:00`).toLocaleDateString(undefined, { day: 'numeric', month: 'short' }) }));
  return (
    <div className="h-52">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} margin={{ top: 6, right: 4, left: -24, bottom: 0 }}>
          <CartesianGrid vertical={false} stroke="rgb(var(--line))" />
          <XAxis dataKey="day" tickLine={false} axisLine={false} tick={{ fontSize: 11, fill: 'rgb(var(--muted))' }} interval="preserveStartEnd" minTickGap={16} />
          <YAxis allowDecimals={false} tickLine={false} axisLine={false} tick={{ fontSize: 11, fill: 'rgb(var(--muted))' }} />
          <Tooltip cursor={{ fill: 'rgb(var(--raised))' }}
            contentStyle={{ background: 'rgb(var(--surface))', border: '1px solid rgb(var(--line))', borderRadius: 6, fontSize: 12, color: 'rgb(var(--ink))' }}
            formatter={(v) => [v, 'Analyses']} labelStyle={{ color: 'rgb(var(--muted))' }} />
          <Bar dataKey="count" fill="rgb(var(--primary))" radius={[3, 3, 0, 0]} maxBarSize={22} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
