# Daily Labour Margin Service

A research artefact built for my BSc dissertation, *Integrating Construction Operational Data using Software Engineering Techniques*.

## What I'm trying to figure out

Most construction SMEs work out their daily labour margin in spreadsheets. When a pay rate or charge-out rate changes (and rates change frequently, often with backdated effective dates), the old value tends to be overwritten in place. By the time someone reviews last quarter's figures, the formulas are using today's rates against last quarter's hours, with no record of the rate that was actually in force at the time.

This project asks whether a small service, scoped to this single calculation, can avoid that error. The dissertation evaluates the service against a fair spreadsheet baseline built in Excel using standard VLOOKUP formulas, on three dimensions:

- accuracy when rates change,
- latency at realistic load,
- behaviour when input data is incomplete or invalid.

## Scope

**In:** timesheets, pay rates, charge-out rates, overtime rules, allowances -> daily labour margin per site.

**Out:** invoices, payments, materials, plant. These are part of the wider cost picture in a real business, but they fall outside the calculation under evaluation. Keeping the scope narrow makes the evaluation tractable in the dissertation timeframe.

## What's actually in the repo

- **A PostgreSQL schema with temporal rate tables.** Every rate row has a `valid_from` and `valid_to`. When a rate changes, the old row is closed off with a `valid_to` date and a new row is inserted, so a January calculation always uses the January rate even if the rate has been edited twice since.
- **An ETL pipeline (pandas -> PostgreSQL).** Seven data-quality checks run in order: not-null, type, range, uniqueness, referential, temporal-overlap, freshness. Rejected rows are written to a `quarantine` table with the reason attached, rather than dropped from the load.
- **A margin engine.** For each timesheet row it looks up the pay rate, charge rate and overtime multiplier valid on that work date, applies any allowances, aggregates per site per day, and writes the result to a `daily_margins` cache table.
- **A FastAPI service.** Six endpoints: sites list, per-site margins, side-by-side comparison, data-quality view, plus triggers for the ETL and the calculator.
- **A Next.js dashboard.** Status overview across all sites, per-site detail with chart and table, a data-quality page, and a multi-site comparison view.

## Running it

**Prerequisites:** Docker Desktop, Python 3.11+, ~2 GB free disk. Ports 3000, 5432 and 8000 must be free.

```bash
# 1. Build and start Postgres (5432), API (8000), and dashboard (3000)
docker compose up -d --build

# 2. Create a local venv for the helper scripts (alembic, ETL, data generator, tests)
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 3. Point alembic and the scripts at the dockerised Postgres
export DATABASE_URL=postgresql://margin:margin@localhost:5432/margin_service

# 4. Apply migrations
alembic upgrade head

# 5. Generate the synthetic dataset (deterministic, seed=42)
python3 scripts/generate_data.py

# 6. Load it through the ETL pipeline
python3 scripts/run_etl.py

# 7. Trigger the margin calculation
curl -X POST http://localhost:8000/api/calculate
```

Useful flags on the ETL: `--data-dir` to point at a different folder, `--dry-run` to validate without writing, `--append` to add a dataset alongside existing data without truncating tables (this is how the anonymised set is layered on top of the synthetic one).

Once that's done:

- Dashboard: <http://localhost:3000> (served by the `dashboard` compose service, so no separate `npm` step needed)
- API docs (auto-generated): <http://localhost:8000/docs>

## Tech choices, briefly

| Layer | Choice | Why |
|---|---|---|
| Database | PostgreSQL 16 | Temporal queries, foreign-key constraints, JSON columns for the quarantine payload |
| ORM | SQLAlchemy 2.0 | Type-safe models, integrates with Alembic |
| Migrations | Alembic | Schema changes need to be reviewable in PRs |
| ETL | pandas | Familiar, fast enough at this scale, easy to test row-by-row |
| API | FastAPI | Auto-generated docs, easy to instrument latency |
| Dashboard | Next.js | Already in my day-job stack, low marginal effort |
| Local dev | Docker Compose | One command, repeatable for an examiner |

## How data moves through

```
CSVs -> ETL (validate + quarantine) -> PostgreSQL -> margin engine -> daily_margins -> FastAPI -> dashboard
```

In summary: input lands in raw tables (or in `quarantine` with a failure reason), the engine pre-calculates per-site daily margin into a cache table, and the API only reads from that cache. The read path never recomputes, which is what keeps response times below the latency target.

## What the database looks like

| Table | Purpose | Temporal? |
|---|---|---|
| sites | Construction sites | no |
| workers | Worker profiles | no |
| pay_rates | What we pay each worker per hour | yes |
| charge_rates | What we charge clients per hour, per role | yes |
| overtime_rules | Multipliers per shift type per site | yes |
| allowances | Daily flat extras (travel, lodge, bonus) | yes |
| timesheets | One row per worker / site / date / shift | no |
| daily_margins | Pre-calculated cache (one row per site per day) | no |
| quarantine | Rejected rows with raw payload + failure reason | no |

## Where the evaluation lands

Run on the synthetic dataset (12,374 input rows), then again with anonymised real-world patterns appended (16,297 rows total):

- **Latency.** All endpoints met the 150 ms p95 SLO. The slowest endpoint was the sites list at 11.0 ms p95 with both datasets loaded, more than an order of magnitude under target.
- **Fault injection.** 6 of 8 injected faults were caught at the ETL boundary. The remaining two are missing-data scenarios: when a CSV is empty there are no rows for the ETL to reject, so the engine logs a warning at calculation time instead. The dissertation discusses why this trade-off is acceptable.
- **Margin signal.** On the anonymised data, SITE-A002 runs at an average margin of -3.84%. Sites at this level are difficult to identify in a spreadsheet-driven review, since the margin is rarely calculated daily and trends are not visible at a glance.

Full numbers in [`results/outputs/benchmark_results.md`](results/outputs/benchmark_results.md).

## Status

ETL, engine, API and dashboard are all implemented. Both synthetic and anonymised datasets load and calculate without warnings.
