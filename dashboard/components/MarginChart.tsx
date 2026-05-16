"use client";

import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from "recharts";

type MarginRow = {
  work_date: string;
  margin_pct: number | null;
  [key: string]: unknown;
};

const COLORS = ["#2563eb", "#dc2626", "#16a34a", "#9333ea", "#ea580c"];

export function SingleSiteChart({ data }: { data: MarginRow[] }) {
  return (
    <ResponsiveContainer width="100%" height={300}>
      <LineChart data={data}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis dataKey="work_date" tick={{ fontSize: 12 }} />
        <YAxis unit="%" tick={{ fontSize: 12 }} />
        <Tooltip />
        <Line
          type="monotone"
          dataKey="margin_pct"
          stroke="#2563eb"
          strokeWidth={2}
          dot={false}
          name="Margin %"
        />
      </LineChart>
    </ResponsiveContainer>
  );
}

export function ComparisonChart({
  data,
}: {
  data: Record<string, { work_date: string; margin_pct: number | null }[]>;
}) {
  // Merge all sites into one dataset keyed by date
  const dateMap: Record<string, Record<string, number | null>> = {};
  const siteIds = Object.keys(data);

  for (const siteId of siteIds) {
    for (const row of data[siteId]) {
      if (!dateMap[row.work_date]) dateMap[row.work_date] = {};
      dateMap[row.work_date][siteId] = row.margin_pct;
    }
  }

  const merged = Object.entries(dateMap)
    .map(([d, vals]) => ({ work_date: d, ...vals }))
    .sort((a, b) => a.work_date.localeCompare(b.work_date));

  return (
    <ResponsiveContainer width="100%" height={400}>
      <LineChart data={merged}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis dataKey="work_date" tick={{ fontSize: 12 }} />
        <YAxis unit="%" tick={{ fontSize: 12 }} />
        <Tooltip />
        <Legend />
        {siteIds.map((id, i) => (
          <Line
            key={id}
            type="monotone"
            dataKey={id}
            stroke={COLORS[i % COLORS.length]}
            strokeWidth={2}
            dot={false}
            name={id}
          />
        ))}
      </LineChart>
    </ResponsiveContainer>
  );
}
