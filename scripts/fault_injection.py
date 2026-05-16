"""
Fault injection tests: feed 8 types of bad data through the ETL and record results.
Run with: python scripts/fault_injection.py

This creates temporary bad CSV files, runs them through the ETL, and reports
what got quarantined vs what slipped through.
"""

import sys
import os
import shutil
from datetime import date
from pathlib import Path

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.database import SessionLocal
from app.etl.pipeline import run_pipeline
from app.models.tables import QuarantineRecord


def setup_base_data(tmp_dir: Path):
    """Write minimal clean CSV files that all fault tests share."""
    pd.DataFrame([
        {"site_id": "SITE-001", "site_name": "Test Site", "client_name": "Client A", "location": "London", "is_active": True},
    ]).to_csv(tmp_dir / "sites.csv", index=False)

    pd.DataFrame([
        {"worker_id": "WRK-0001", "first_name": "John", "last_name": "Smith", "role": "Labourer", "email": "", "is_active": True},
    ]).to_csv(tmp_dir / "workers.csv", index=False)

    pd.DataFrame([
        {"rate_id": 1, "worker_id": "WRK-0001", "role": "Labourer", "site_id": "SITE-001",
         "hourly_rate": 18.00, "currency": "GBP", "valid_from": "2025-09-01", "valid_to": "2026-04-30"},
    ]).to_csv(tmp_dir / "pay_rates.csv", index=False)

    pd.DataFrame([
        {"rate_id": 1, "client_name": "Client A", "role": "Labourer", "site_id": "SITE-001",
         "hourly_rate": 25.00, "currency": "GBP", "valid_from": "2025-09-01", "valid_to": "2026-04-30"},
    ]).to_csv(tmp_dir / "charge_rates.csv", index=False)

    pd.DataFrame([
        {"rule_id": 1, "site_id": "SITE-001", "role": "", "day_type": "weekday",
         "multiplier": 1.0, "valid_from": "2025-09-01", "valid_to": "2026-04-30"},
        {"rule_id": 2, "site_id": "SITE-001", "role": "", "day_type": "saturday",
         "multiplier": 1.5, "valid_from": "2025-09-01", "valid_to": "2026-04-30"},
    ]).to_csv(tmp_dir / "overtime_rules.csv", index=False)

    pd.DataFrame([
        {"allowance_id": 1, "site_id": "SITE-001", "role": "", "allowance_type": "travel",
         "daily_amount": 20.00, "currency": "GBP", "valid_from": "2025-09-01", "valid_to": "2026-04-30"},
    ]).to_csv(tmp_dir / "allowances.csv", index=False)


def run_fault_test(name: str, description: str, modify_fn):
    """Run a single fault injection test."""
    tmp_dir = Path(f"/tmp/fault_test_{name}")
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir)
    tmp_dir.mkdir()

    # Start with clean base data
    setup_base_data(tmp_dir)

    # Apply the fault
    modify_fn(tmp_dir)

    # Run ETL
    session = SessionLocal()
    try:
        result = run_pipeline(tmp_dir, session, reference_date=date(2026, 4, 2))
        quarantined = session.query(QuarantineRecord).all()

        q_reasons = [f"[{q.check_name}] {q.failure_reason}" for q in quarantined]

        return {
            "name": name,
            "description": description,
            "loaded": result.total_loaded,
            "quarantined": result.total_quarantined,
            "reasons": q_reasons,
            "caught": result.total_quarantined > 0,
        }
    finally:
        session.close()
        shutil.rmtree(tmp_dir, ignore_errors=True)


# === The 8 fault types ===

def fault_1_duplicate_timesheet(tmp_dir):
    """Inject a duplicate timesheet (same worker/site/date/shift)."""
    pd.DataFrame([
        {"timesheet_id": 1, "worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": "2025-10-01", "hours_worked": 10.0, "shift_type": "weekday"},
        {"timesheet_id": 2, "worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": "2025-10-01", "hours_worked": 10.0, "shift_type": "weekday"},
    ]).to_csv(tmp_dir / "timesheets.csv", index=False)


def fault_2_backdated_rate_change(tmp_dir):
    """Two pay rates with overlapping validity periods (backdated change)."""
    pd.DataFrame([
        {"rate_id": 1, "worker_id": "WRK-0001", "role": "Labourer", "site_id": "SITE-001",
         "hourly_rate": 18.00, "currency": "GBP", "valid_from": "2025-09-01", "valid_to": "2025-12-31"},
        {"rate_id": 2, "worker_id": "WRK-0001", "role": "Labourer", "site_id": "SITE-001",
         "hourly_rate": 20.00, "currency": "GBP", "valid_from": "2025-12-01", "valid_to": "2026-04-30"},
    ]).to_csv(tmp_dir / "pay_rates.csv", index=False)

    pd.DataFrame([
        {"timesheet_id": 1, "worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": "2025-10-01", "hours_worked": 10.0, "shift_type": "weekday"},
    ]).to_csv(tmp_dir / "timesheets.csv", index=False)


def fault_3_impossible_hours(tmp_dir):
    """25 hours in a day, physically impossible."""
    pd.DataFrame([
        {"timesheet_id": 1, "worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": "2025-10-01", "hours_worked": 25.0, "shift_type": "weekday"},
    ]).to_csv(tmp_dir / "timesheets.csv", index=False)


def fault_4_missing_allowance(tmp_dir):
    """Empty allowances file: site has no allowances configured."""
    pd.DataFrame(columns=["allowance_id", "site_id", "role", "allowance_type", "daily_amount", "currency", "valid_from", "valid_to"]).to_csv(tmp_dir / "allowances.csv", index=False)

    pd.DataFrame([
        {"timesheet_id": 1, "worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": "2025-10-01", "hours_worked": 10.0, "shift_type": "weekday"},
    ]).to_csv(tmp_dir / "timesheets.csv", index=False)


def fault_5_wrong_site_reference(tmp_dir):
    """Timesheet references a site that doesn't exist."""
    pd.DataFrame([
        {"timesheet_id": 1, "worker_id": "WRK-0001", "site_id": "SITE-999", "work_date": "2025-10-01", "hours_worked": 10.0, "shift_type": "weekday"},
    ]).to_csv(tmp_dir / "timesheets.csv", index=False)


def fault_6_overlapping_rate_periods(tmp_dir):
    """Two charge rates valid on the same date for the same role/site."""
    pd.DataFrame([
        {"rate_id": 1, "client_name": "Client A", "role": "Labourer", "site_id": "SITE-001",
         "hourly_rate": 25.00, "currency": "GBP", "valid_from": "2025-09-01", "valid_to": "2025-12-31"},
        {"rate_id": 2, "client_name": "Client A", "role": "Labourer", "site_id": "SITE-001",
         "hourly_rate": 28.00, "currency": "GBP", "valid_from": "2025-12-01", "valid_to": "2026-04-30"},
    ]).to_csv(tmp_dir / "charge_rates.csv", index=False)

    pd.DataFrame([
        {"timesheet_id": 1, "worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": "2025-10-01", "hours_worked": 10.0, "shift_type": "weekday"},
    ]).to_csv(tmp_dir / "timesheets.csv", index=False)


def fault_7_future_dated_timesheet(tmp_dir):
    """Timesheet dated 6 months in the future."""
    pd.DataFrame([
        {"timesheet_id": 1, "worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": "2027-01-15", "hours_worked": 10.0, "shift_type": "weekday"},
    ]).to_csv(tmp_dir / "timesheets.csv", index=False)


def fault_8_rate_deleted(tmp_dir):
    """No pay rates at all (simulating a deleted rate file)."""
    pd.DataFrame(columns=["rate_id", "worker_id", "role", "site_id", "hourly_rate", "currency", "valid_from", "valid_to"]).to_csv(tmp_dir / "pay_rates.csv", index=False)

    pd.DataFrame([
        {"timesheet_id": 1, "worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": "2025-10-01", "hours_worked": 10.0, "shift_type": "weekday"},
    ]).to_csv(tmp_dir / "timesheets.csv", index=False)


FAULTS = [
    ("1_duplicate_timesheet", "Duplicate timesheet (same worker/site/date/shift)", fault_1_duplicate_timesheet),
    ("2_backdated_rate_change", "Overlapping pay rate periods (backdated change)", fault_2_backdated_rate_change),
    ("3_impossible_hours", "25 hours in one day", fault_3_impossible_hours),
    ("4_missing_allowance", "No allowances for site", fault_4_missing_allowance),
    ("5_wrong_site_reference", "Timesheet references non-existent site", fault_5_wrong_site_reference),
    ("6_overlapping_rate_periods", "Overlapping charge rate periods", fault_6_overlapping_rate_periods),
    ("7_future_dated_timesheet", "Timesheet dated 6 months in the future", fault_7_future_dated_timesheet),
    ("8_rate_deleted", "Pay rate deleted entirely", fault_8_rate_deleted),
]


def main():
    print("=" * 70)
    print("FAULT INJECTION TESTS")
    print("=" * 70)

    results = []
    for name, desc, fn in FAULTS:
        print(f"\n--- Fault {name} ---")
        print(f"    {desc}")
        r = run_fault_test(name, desc, fn)
        results.append(r)

        if r["caught"]:
            print(f"    CAUGHT: {r['quarantined']} record(s) quarantined")
            for reason in r["reasons"]:
                print(f"      {reason}")
        else:
            print(f"    NOT CAUGHT: {r['loaded']} records loaded, 0 quarantined")

    # Summary table
    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print(f"\n{'Fault':<45} {'Caught?':>8} {'Quarantined':>12}")
    print("-" * 70)
    caught_count = 0
    for r in results:
        status = "YES" if r["caught"] else "NO"
        if r["caught"]:
            caught_count += 1
        print(f"{r['description']:<45} {status:>8} {r['quarantined']:>12}")

    print("-" * 70)
    print(f"\nFaults caught: {caught_count}/{len(results)}")
    print(f"Faults missed: {len(results) - caught_count}/{len(results)}")


if __name__ == "__main__":
    main()
