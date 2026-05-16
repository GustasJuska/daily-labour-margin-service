"use client";

import { useEffect, useState } from "react";

const API = "http://localhost:8000/api";

type QualityData = {
  total_quarantined: number;
  total_processed: number;
  records: {
    source_table: string;
    check_name: string | null;
    failure_reason: string;
    quarantined_at: string | null;
  }[];
};

export default function DataQuality() {
  const [data, setData] = useState<QualityData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch(`${API}/quality`)
      .then((r) => r.json())
      .then(setData)
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <p className="text-gray-500">Loading...</p>;
  if (!data) return <p className="text-red-500">Failed to load data</p>;

  return (
    <div>
      <h1 className="text-2xl font-bold mb-4">Data Quality</h1>

      <div className="flex gap-4 mb-6">
        <div className="bg-white rounded shadow px-6 py-4">
          <p className="text-3xl font-bold text-green-600">
            {data.total_processed.toLocaleString()}
          </p>
          <p className="text-sm text-gray-500">Records processed</p>
        </div>
        <div className="bg-white rounded shadow px-6 py-4">
          <p className={`text-3xl font-bold ${data.total_quarantined > 0 ? "text-red-600" : "text-green-600"}`}>
            {data.total_quarantined}
          </p>
          <p className="text-sm text-gray-500">Records quarantined</p>
        </div>
      </div>

      {data.records.length === 0 ? (
        <div className="bg-white rounded shadow p-8 text-center text-gray-500">
          No quarantined records. All data passed quality checks.
        </div>
      ) : (
        <div className="bg-white rounded shadow overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left text-gray-500">
                <th className="px-4 py-3">Source Table</th>
                <th className="px-4 py-3">Check</th>
                <th className="px-4 py-3">Reason</th>
                <th className="px-4 py-3">When</th>
              </tr>
            </thead>
            <tbody>
              {data.records.map((r, i) => (
                <tr key={i} className="border-b hover:bg-gray-50">
                  <td className="px-4 py-2">{r.source_table}</td>
                  <td className="px-4 py-2">{r.check_name || "-"}</td>
                  <td className="px-4 py-2 text-red-700">{r.failure_reason}</td>
                  <td className="px-4 py-2 text-gray-500">{r.quarantined_at}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
