"""Integration tests for the full ETL pipeline."""

import sys
import os
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.etl.pipeline import run_pipeline
from app.models.tables import (
    Site, Worker, PayRate, ChargeRate, OvertimeRule,
    Allowance, Timesheet, QuarantineRecord,
)


class TestFullRun:

    def test_loads_all_tables(self, db_session, synthetic_data_dir):
        result = run_pipeline(
            synthetic_data_dir, db_session,
            reference_date=date(2026, 4, 2),
        )
        assert not result.errors
        assert result.tables_loaded["sites"] == 15
        assert result.tables_loaded["workers"] == 70
        assert result.tables_loaded["pay_rates"] == 125
        assert result.tables_loaded["charge_rates"] == 68
        assert result.tables_loaded["overtime_rules"] == 60
        assert result.tables_loaded["allowances"] == 24
        assert result.tables_loaded["timesheets"] == 12012

    def test_total_loaded(self, db_session, synthetic_data_dir):
        result = run_pipeline(
            synthetic_data_dir, db_session,
            reference_date=date(2026, 4, 2),
        )
        assert result.total_loaded == 12374

    def test_no_quarantine_for_clean_data(self, db_session, synthetic_data_dir):
        result = run_pipeline(
            synthetic_data_dir, db_session,
            reference_date=date(2026, 4, 2),
        )
        assert result.total_quarantined == 0
        assert db_session.query(QuarantineRecord).count() == 0

    def test_rows_actually_in_db(self, db_session, synthetic_data_dir):
        run_pipeline(
            synthetic_data_dir, db_session,
            reference_date=date(2026, 4, 2),
        )
        assert db_session.query(Site).count() == 15
        assert db_session.query(Worker).count() == 70
        assert db_session.query(Timesheet).count() == 12012


class TestDryRun:

    def test_no_inserts(self, db_session, synthetic_data_dir):
        result = run_pipeline(
            synthetic_data_dir, db_session, dry_run=True,
            reference_date=date(2026, 4, 2),
        )
        assert result.total_loaded == 12374
        assert db_session.query(Site).count() == 0
        assert db_session.query(Timesheet).count() == 0


class TestBadData:

    def test_quarantines_bad_rows(self, db_session, tmp_path):
        # minimal valid sites + workers
        pd.DataFrame([
            {"site_id": "SITE-001", "site_name": "Good Site", "client_name": "Client", "location": "London", "is_active": True},
        ]).to_csv(tmp_path / "sites.csv", index=False)

        pd.DataFrame([
            {"worker_id": "WRK-0001", "first_name": "John", "last_name": "Smith", "role": "Labourer", "email": "", "is_active": True},
        ]).to_csv(tmp_path / "workers.csv", index=False)

        # one good rate, one under minimum
        pd.DataFrame([
            {"rate_id": 1, "worker_id": "WRK-0001", "role": "Labourer", "site_id": "SITE-001", "hourly_rate": 18.0, "currency": "GBP", "valid_from": "2025-09-01", "valid_to": "2026-04-30"},
            {"rate_id": 2, "worker_id": "WRK-0001", "role": "Labourer", "site_id": "SITE-001", "hourly_rate": 3.50, "currency": "GBP", "valid_from": "2025-06-01", "valid_to": "2025-08-31"},
        ]).to_csv(tmp_path / "pay_rates.csv", index=False)

        pd.DataFrame([
            {"rate_id": 1, "client_name": "Client", "role": "Labourer", "site_id": "SITE-001", "hourly_rate": 25.0, "currency": "GBP", "valid_from": "2025-09-01", "valid_to": "2026-04-30"},
        ]).to_csv(tmp_path / "charge_rates.csv", index=False)

        pd.DataFrame([
            {"rule_id": 1, "site_id": "SITE-001", "role": "", "day_type": "weekday", "multiplier": 1.0, "valid_from": "2025-09-01", "valid_to": "2026-04-30"},
        ]).to_csv(tmp_path / "overtime_rules.csv", index=False)

        pd.DataFrame([
            {"allowance_id": 1, "site_id": "SITE-001", "role": "", "allowance_type": "travel", "daily_amount": 20.0, "currency": "GBP", "valid_from": "2025-09-01", "valid_to": "2026-04-30"},
        ]).to_csv(tmp_path / "allowances.csv", index=False)

        # one good, one hours too high, one unknown worker
        pd.DataFrame([
            {"timesheet_id": 1, "worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": "2025-10-01", "hours_worked": 10.0, "shift_type": "weekday"},
            {"timesheet_id": 2, "worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": "2025-10-02", "hours_worked": 20.0, "shift_type": "weekday"},
            {"timesheet_id": 3, "worker_id": "WRK-9999", "site_id": "SITE-001", "work_date": "2025-10-03", "hours_worked": 8.0, "shift_type": "weekday"},
        ]).to_csv(tmp_path / "timesheets.csv", index=False)

        result = run_pipeline(tmp_path, db_session, reference_date=date(2026, 4, 2))

        assert result.tables_quarantined.get("pay_rates", 0) == 1
        assert result.tables_quarantined.get("timesheets", 0) == 2
        assert result.total_quarantined == 3

        q_records = db_session.query(QuarantineRecord).all()
        assert len(q_records) == 3
        check_names = {r.check_name for r in q_records}
        assert "range_check" in check_names
        assert "referential" in check_names


class TestMissingFiles:

    def test_returns_error(self, db_session, tmp_path):
        result = run_pipeline(tmp_path, db_session)
        assert len(result.errors) > 0
        assert "not found" in result.errors[0].lower()
