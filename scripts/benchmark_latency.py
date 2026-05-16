"""
Latency benchmark: hit each API endpoint 100 times and report p50/p95/p99.
Run with: python scripts/benchmark_latency.py

Requires the API to be running: uvicorn app.main:app --port 8000
"""

import csv
import sys
import os
import time
import statistics
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import httpx

API = "http://localhost:8000/api"
RUNS = 100
RESULTS_DIR = Path(__file__).parent.parent / "results"


def build_endpoints() -> list[tuple[str, str]]:
    """Auto-detect site IDs from the API so the benchmark works with any dataset."""
    client = httpx.Client()
    resp = client.get(f"{API}/sites")
    resp.raise_for_status()
    sites = resp.json()
    client.close()

    if len(sites) < 2:
        print(f"Warning: only {len(sites)} site(s) found, compare endpoint needs 2+")

    site1 = sites[0]["site_id"] if sites else "SITE-001"
    site2 = sites[1]["site_id"] if len(sites) >= 2 else site1

    return [
        ("GET /api/sites", f"{API}/sites"),
        (f"GET /api/margins/{site1}", f"{API}/margins/{site1}"),
        (f"GET /api/margins/{site1} (filtered)", f"{API}/margins/{site1}?start=2025-10-01&end=2025-10-31"),
        ("GET /api/margins/compare", f"{API}/margins/compare?sites={site1},{site2}"),
        ("GET /api/quality", f"{API}/quality"),
    ]


def measure(url: str, n: int = RUNS) -> list[float]:
    """Hit a URL n times, return list of response times in ms."""
    times = []
    client = httpx.Client()
    # Warm-up request (don't count it)
    client.get(url)

    for _ in range(n):
        start = time.perf_counter()
        r = client.get(url)
        elapsed = (time.perf_counter() - start) * 1000  # ms
        assert r.status_code == 200
        times.append(elapsed)

    client.close()
    return times


def percentile(data: list[float], p: int) -> float:
    """Calculate the p-th percentile."""
    sorted_data = sorted(data)
    idx = int(len(sorted_data) * p / 100)
    return sorted_data[min(idx, len(sorted_data) - 1)]


def main():
    RESULTS_DIR.mkdir(exist_ok=True)

    endpoints = build_endpoints()

    print(f"Latency Benchmark ({RUNS} requests per endpoint)\n")
    print(f"{'Endpoint':<40} {'Min':>8} {'Mean':>8} {'p50':>8} {'p95':>8} {'p99':>8} {'Max':>8} {'StdDev':>8} {'Pass?':>8}")
    print("-" * 96)

    all_pass = True
    summary_rows = []
    all_raw = []

    for name, url in endpoints:
        times = measure(url)
        mn = min(times)
        mean = statistics.mean(times)
        p50 = percentile(times, 50)
        p95 = percentile(times, 95)
        p99 = percentile(times, 99)
        mx = max(times)
        sd = statistics.stdev(times)
        passed = p95 <= 150

        if not passed:
            all_pass = False

        print(f"{name:<40} {mn:>6.1f}ms {mean:>6.1f}ms {p50:>6.1f}ms {p95:>6.1f}ms {p99:>6.1f}ms {mx:>6.1f}ms {sd:>6.2f}ms {'PASS' if passed else 'FAIL':>8}")

        summary_rows.append({
            "endpoint": name,
            "min_ms": round(mn, 2),
            "mean_ms": round(mean, 2),
            "p50_ms": round(p50, 2),
            "p95_ms": round(p95, 2),
            "p99_ms": round(p99, 2),
            "max_ms": round(mx, 2),
            "stddev_ms": round(sd, 2),
            "pass": "PASS" if passed else "FAIL",
        })

        for i, t in enumerate(times):
            all_raw.append({"endpoint": name, "request_num": i + 1, "latency_ms": round(t, 2)})

    print("-" * 96)
    print(f"\nTarget: p95 <= 150ms")
    print(f"Result: {'ALL PASSED' if all_pass else 'SOME FAILED'}")

    # Save summary CSV
    summary_path = RESULTS_DIR / "latency_summary.csv"
    with open(summary_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=summary_rows[0].keys())
        w.writeheader()
        w.writerows(summary_rows)
    print(f"\nSummary saved to {summary_path}")

    # Save raw timings CSV (for histograms)
    raw_path = RESULTS_DIR / "latency_raw.csv"
    with open(raw_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=all_raw[0].keys())
        w.writeheader()
        w.writerows(all_raw)
    print(f"Raw data saved to {raw_path} ({len(all_raw)} measurements)")


if __name__ == "__main__":
    main()
