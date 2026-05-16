"""
Quick validation: can all models be imported and do they generate valid SQL?
Run with: python tests/test_schema.py
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import create_engine, inspect
from app.database import Base
from app.models import (
    Site, Worker, PayRate, ChargeRate, OvertimeRule,
    Allowance, Timesheet, QuarantineRecord, DailyMargin,
)


def test_schema():
    """Create all tables in an in-memory SQLite DB to verify the schema."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    inspector = inspect(engine)
    tables = inspector.get_table_names()

    expected = [
        "sites", "workers", "pay_rates", "charge_rates",
        "overtime_rules", "allowances", "timesheets",
        "quarantine", "daily_margins",
    ]

    print(f"Tables created: {len(tables)}")
    for t in sorted(tables):
        cols = [c["name"] for c in inspector.get_columns(t)]
        print(f"  {t}: {', '.join(cols)}")

    missing = set(expected) - set(tables)
    if missing:
        print(f"\nMISSING TABLES: {missing}")
        sys.exit(1)

    # Check temporal tables have valid_from and valid_to
    temporal_tables = ["pay_rates", "charge_rates", "overtime_rules", "allowances"]
    for t in temporal_tables:
        cols = [c["name"] for c in inspector.get_columns(t)]
        assert "valid_from" in cols, f"{t} missing valid_from"
        assert "valid_to" in cols, f"{t} missing valid_to"
        print(f"  OK: {t} has temporal columns")

    # Check timesheets has the unique constraint columns
    ts_cols = [c["name"] for c in inspector.get_columns("timesheets")]
    for col in ["worker_id", "site_id", "work_date", "hours_worked", "shift_type"]:
        assert col in ts_cols, f"timesheets missing {col}"
    print(f"  OK: timesheets has all required columns")

    # Check quarantine has raw_data and failure_reason
    q_cols = [c["name"] for c in inspector.get_columns("quarantine")]
    assert "raw_data" in q_cols
    assert "failure_reason" in q_cols
    print(f"  OK: quarantine has rejection tracking columns")

    print(f"\nAll {len(expected)} tables created successfully. Schema is valid.")


if __name__ == "__main__":
    test_schema()
