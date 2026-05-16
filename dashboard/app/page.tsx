"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import StatusDot from "@/components/StatusDot";

const API = "http://localhost:8000/api";

type SiteRow = {
  site_id: string;
  site_name: string;
  client_name: string;
  latest_date: string | null;
  latest_margin_pct: number | null;
  avg_margin_pct_7d: number | null;
  latest_worker_count: number;
  status: string;
};

export default function Overview() {
  const [sites, setSites] = useState<SiteRow[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch(`${API}/sites`)
      .then((r) => r.json())
      .then(setSites)
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <p className="text-gray-500">Loading...</p>;

  return (
    <div>
      <h1 className="text-2xl font-bold mb-4">Site Overview</h1>
      <table className="w-full bg-white rounded shadow text-sm">
        <thead>
          <tr className="border-b text-left text-gray-500">
            <th className="px-4 py-3">Status</th>
            <th className="px-4 py-3">Site</th>
            <th className="px-4 py-3">Client</th>
            <th className="px-4 py-3">Latest Margin</th>
            <th className="px-4 py-3">7-Day Avg</th>
            <th className="px-4 py-3">Workers</th>
            <th className="px-4 py-3">Last Updated</th>
          </tr>
        </thead>
        <tbody>
          {sites.map((s) => (
            <tr key={s.site_id} className="border-b hover:bg-gray-50">
              <td className="px-4 py-3">
                <StatusDot status={s.status} />
              </td>
              <td className="px-4 py-3">
                <Link
                  href={`/sites/${s.site_id}`}
                  className="text-blue-600 hover:underline font-medium"
                >
                  {s.site_name}
                </Link>
              </td>
              <td className="px-4 py-3 text-gray-600">{s.client_name}</td>
              <td className="px-4 py-3">
                {s.latest_margin_pct != null
                  ? `${s.latest_margin_pct.toFixed(1)}%`
                  : "-"}
              </td>
              <td className="px-4 py-3">
                {s.avg_margin_pct_7d != null
                  ? `${s.avg_margin_pct_7d.toFixed(1)}%`
                  : "-"}
              </td>
              <td className="px-4 py-3">{s.latest_worker_count}</td>
              <td className="px-4 py-3 text-gray-500">{s.latest_date}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
