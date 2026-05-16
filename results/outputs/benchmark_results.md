

## Latency Benchmark (100 requests per endpoint)

| Endpoint | p50 | p95 | p99 | Max | Pass? |
|----------|-----|-----|-----|-----|-------|
| GET /api/sites | 9.3ms | 10.8ms | 12.1ms | 12.1ms | PASS |
| GET /api/margins/SITE-001 | 3.7ms | 4.6ms | 13.9ms | 13.9ms | PASS |
| GET /api/margins/SITE-001 (filtered) | 1.8ms | 2.4ms | 2.7ms | 2.7ms | PASS |
| GET /api/margins/compare | 5.4ms | 6.6ms | 16.4ms | 16.4ms | PASS |
| GET /api/quality | 2.1ms | 3.2ms | 4.4ms | 4.4ms | PASS |

**Target:** p95 <= 150ms
**Result:** ALL PASSED. Highest p95 was 10.8ms (sites list), 14x under target.

---

## Fault Injection (8 fault types)

| # | Fault | Caught? | Check That Fired | Detail |
|---|-------|---------|-----------------|--------|
| F1 | Duplicate timesheet (same worker/site/date/shift) | YES | uniqueness | Duplicate record quarantined |
| F2 | Overlapping pay rate periods (backdated change) | YES | temporal_overlap | Period starting 2025-12-01 overlaps with period ending 2025-12-31 |
| F3 | 25 hours in one day | YES | range_check | hours_worked=25.0 out of range [0.01, 16.0] |
| F4 | No allowances for site | NO | - | Empty data is valid (no rows to reject). This is a data completeness issue, not a data quality issue. The margin calculator continues without allowances rather than failing. |
| F5 | Timesheet references non-existent site | YES | referential | site_id=SITE-999 not found in sites |
| F6 | Overlapping charge rate periods | YES | temporal_overlap | Period starting 2025-12-01 overlaps with period ending 2025-12-31 |
| F7 | Timesheet dated 6 months in the future | YES | freshness | work_date=2027-01-15 is more than 30 days in the future |
| F8 | Pay rate deleted entirely | NO | - | Empty data is valid (no pay rate rows to reject). The timesheet loads but the margin calculator will find no matching rate and log a warning. |

**Faults caught: 6/8**
**Faults missed: 2/8** (both are "missing data" scenarios. The ETL correctly loads valid rows; the missing data manifests as a calculation-time warning, not an ETL rejection.)

---

## Data Loaded (synthetic dataset, seed=42)

| Table | Rows | Quarantined |
|-------|------|-------------|
| sites | 15 | 0 |
| workers | 70 | 0 |
| pay_rates | 125 | 0 |
| charge_rates | 68 | 0 |
| overtime_rules | 60 | 0 |
| allowances | 24 | 0 |
| timesheets | 12,012 | 0 |
| **Total** | **12,374** | **0** |

## Margin Calculation (synthetic)

- 3,037 daily margin rows across 15 sites
- 0 warnings
- Date range: Sep 2025 - Apr 2026

---


### ETL Load (appended alongside synthetic)

| Table | Rows | Quarantined |
|-------|------|-------------|
| sites | 3 | 0 |
| workers | 90 | 0 |
| pay_rates | 106 | 0 |
| charge_rates | 15 | 0 |
| overtime_rules | 12 | 0 |
| allowances | 4 | 0 |
| timesheets | 3,693 | 0 |
| **Total** | **3,923** | **0** |

### Margin Calculation (combined dataset)

- 3,197 daily margin rows across 18 sites (15 synthetic + 3 anonymised)
- 160 anonymised daily margin rows (52 + 54 + 54)
- 0 warnings

### Anonymised Site Margins

| Site | Days | Avg Margin % | Min | Max | Avg Workers |
|------|------|-------------|-----|-----|-------------|
| SITE-A001 | 52 | 10.66% | 6.59% | 23.30% | 23.6 |
| SITE-A002 | 54 | -3.84% | -8.50% | 8.03% | 22.6 |
| SITE-A003 | 54 | 11.16% | 4.63% | 17.92% | 23.0 |

**Finding:** SITE-A002 consistently runs negative margins (avg -3.84%), indicating costs exceed revenue. This is the type of insight the service is designed to surface: a site that would otherwise go unnoticed in manual spreadsheet reviews.

### Latency Benchmark (with both datasets loaded, 16,297 total rows)

| Endpoint | p50 | p95 | p99 | Max | Pass? |
|----------|-----|-----|-----|-----|-------|
| GET /api/sites | 10.2ms | 11.0ms | 11.9ms | 11.9ms | PASS |
| GET /api/margins/SITE-001 | 3.3ms | 4.5ms | 20.6ms | 20.6ms | PASS |
| GET /api/margins/SITE-001 (filtered) | 1.6ms | 2.3ms | 2.8ms | 2.8ms | PASS |
| GET /api/margins/compare | 4.8ms | 6.0ms | 20.9ms | 20.9ms | PASS |
| GET /api/quality | 2.0ms | 3.1ms | 4.3ms | 4.3ms | PASS |

**Result:** ALL PASSED. p95 <= 150ms target met on all endpoints, even with 30% more data loaded.
