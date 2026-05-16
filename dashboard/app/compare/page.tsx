"use client";

import { useEffect, useState } from "react";
import { ComparisonChart } from "@/components/MarginChart";

const API = "http://localhost:8000/api";

type SiteOption = { site_id: string; site_name: string };

export default function Compare() {
  const [sites, setSites] = useState<SiteOption[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [chartData, setChartData] = useState<Record<string, { work_date: string; margin_pct: number | null }[]>>({});
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    fetch(`${API}/sites`)
      .then((r) => r.json())
      .then((data: SiteOption[]) => setSites(data));
  }, []);

  const toggleSite = (siteId: string) => {
    setSelected((prev) =>
      prev.includes(siteId)
        ? prev.filter((s) => s !== siteId)
        : prev.length < 5
          ? [...prev, siteId]
          : prev
    );
  };

  useEffect(() => {
    if (selected.length === 0) {
      setChartData({});
      return;
    }
    setLoading(true);
    fetch(`${API}/margins/compare?sites=${selected.join(",")}`)
      .then((r) => r.json())
      .then(setChartData)
      .finally(() => setLoading(false));
  }, [selected]);

  return (
    <div>
      <h1 className="text-2xl font-bold mb-4">Compare Sites</h1>

      <div className="bg-white rounded shadow p-4 mb-6">
        <p className="text-sm text-gray-500 mb-3">
          Select up to 5 sites to compare their daily margin %
        </p>
        <div className="flex flex-wrap gap-2">
          {sites.map((s) => (
            <button
              key={s.site_id}
              onClick={() => toggleSite(s.site_id)}
              className={`px-3 py-1 rounded text-sm border ${
                selected.includes(s.site_id)
                  ? "bg-blue-100 border-blue-400 text-blue-700"
                  : "bg-white border-gray-300 text-gray-600 hover:bg-gray-50"
              }`}
            >
              {s.site_name}
            </button>
          ))}
        </div>
      </div>

      {loading && <p className="text-gray-500">Loading chart...</p>}

      {!loading && selected.length > 0 && Object.keys(chartData).length > 0 && (
        <div className="bg-white rounded shadow p-4">
          <ComparisonChart data={chartData} />
        </div>
      )}

      {!loading && selected.length === 0 && (
        <div className="bg-white rounded shadow p-8 text-center text-gray-500">
          Pick some sites above to compare them.
        </div>
      )}
    </div>
  );
}
