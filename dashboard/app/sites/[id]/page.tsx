"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { SingleSiteChart } from "@/components/MarginChart";

const API = "http://localhost:8000/api";

type MarginRow = {
  work_date: string;
  total_cost: number;
  total_revenue: number;
  margin_amount: number;
  margin_pct: number | null;
  worker_count: number;
  total_hours: number;
};

export default function SiteDetail() {
  const params = useParams();
  const siteId = params.id as string;
  const [data, setData] = useState<MarginRow[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch(`${API}/margins/${siteId}`)
      .then((r) => r.json())
      .then(setData)
      .finally(() => setLoading(false));
  }, [siteId]);

  if (loading) return <p className="text-gray-500">Loading...</p>;

  return (
    <div>
      <h1 className="text-2xl font-bold mb-1">{siteId}</h1>
      <p className="text-gray-500 mb-6">{data.length} days of margin data</p>

      <div className="bg-white rounded shadow p-4 mb-6">
        <h2 className="text-lg font-semibold mb-3">Daily Margin %</h2>
        <SingleSiteChart data={data} />
      </div>

      <div className="bg-white rounded shadow overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b text-left text-gray-500">
              <th className="px-4 py-3">Date</th>
              <th className="px-4 py-3">Workers</th>
              <th className="px-4 py-3">Hours</th>
              <th className="px-4 py-3">Cost</th>
              <th className="px-4 py-3">Revenue</th>
              <th className="px-4 py-3">Margin</th>
              <th className="px-4 py-3">Margin %</th>
            </tr>
          </thead>
          <tbody>
            {data
              .slice()
              .reverse()
              .slice(0, 30)
              .map((r) => (
                <tr key={r.work_date} className="border-b hover:bg-gray-50">
                  <td className="px-4 py-2">{r.work_date}</td>
                  <td className="px-4 py-2">{r.worker_count}</td>
                  <td className="px-4 py-2">{r.total_hours}</td>
                  <td className="px-4 py-2">
                    £{r.total_cost.toLocaleString("en-GB", { minimumFractionDigits: 2 })}
                  </td>
                  <td className="px-4 py-2">
                    £{r.total_revenue.toLocaleString("en-GB", { minimumFractionDigits: 2 })}
                  </td>
                  <td className="px-4 py-2">
                    £{r.margin_amount.toLocaleString("en-GB", { minimumFractionDigits: 2 })}
                  </td>
                  <td className="px-4 py-2">
                    {r.margin_pct != null ? `${r.margin_pct.toFixed(1)}%` : "-"}
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
