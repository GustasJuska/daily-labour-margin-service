"""Tests for the ETL load stage."""

import sys
import os
from datetime import date

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.etl.loader import load_clean_rows, load_quarantine, clear_table
from app.etl.config import SITES_CONFIG, TIMESHEETS_CONFIG, OVERTIME_RULES_CONFIG
from app.models.tables import Site, Timesheet, OvertimeRule, QuarantineRecord


class TestLoadCleanRows:

    def test_inserts_sites(self, db_session):
        df = pd.DataFrame([
            {"site_id": "SITE-001", "site_name": "Test Site", "client_name": "Test Client", "location": "London", "is_active": True},
            {"site_id": "SITE-002", "site_name": "Site Two", "client_name": "Client B", "location": "Leeds", "is_active": True},
        ])
        count = load_clean_rows(db_session, SITES_CONFIG, df)
        assert count == 2
        assert db_session.query(Site).count() == 2

    def test_drops_csv_id_column(self, db_session):
        from app.models.tables import Worker
        db_session.execute(
            Site.__table__.insert(),
            [{"site_id": "SITE-001", "site_name": "S", "client_name": "C", "is_active": True}],
        )
        db_session.execute(
            Worker.__table__.insert(),
            [{"worker_id": "WRK-0001", "first_name": "J", "last_name": "S", "role": "Labourer", "is_active": True}],
        )
        db_session.flush()

        df = pd.DataFrame([
            {"timesheet_id": 999, "worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": date(2025, 10, 1), "hours_worked": 10.0, "shift_type": "weekday"},
        ])
        load_clean_rows(db_session, TIMESHEETS_CONFIG, df)
        ts = db_session.query(Timesheet).first()
        assert ts.timesheet_id != 999  # DB assigned its own ID

    def test_nan_becomes_null(self, db_session):
        db_session.execute(
            Site.__table__.insert(),
            [{"site_id": "SITE-001", "site_name": "S", "client_name": "C", "is_active": True}],
        )
        db_session.flush()

        df = pd.DataFrame([
            {"rule_id": 1, "site_id": "SITE-001", "role": float("nan"), "day_type": "weekday", "multiplier": 1.0, "valid_from": date(2025, 9, 1), "valid_to": date(2026, 4, 30)},
        ])
        load_clean_rows(db_session, OVERTIME_RULES_CONFIG, df)
        rule = db_session.query(OvertimeRule).first()
        assert rule.role is None

    def test_empty_dataframe(self, db_session):
        df = pd.DataFrame()
        count = load_clean_rows(db_session, SITES_CONFIG, df)
        assert count == 0


class TestLoadQuarantine:

    def test_inserts_rejections(self, db_session):
        rejections = [
            {
                "raw_data": {"worker_id": "WRK-9999", "hours_worked": 10.0},
                "failure_reason": "Referential integrity: worker_id=WRK-9999 not found",
                "check_name": "referential",
            },
            {
                "raw_data": {"worker_id": "WRK-0001", "hours_worked": 25.0},
                "failure_reason": "hours_worked=25.0 out of range [0.01, 16.0]",
                "check_name": "range_check",
            },
        ]
        count = load_quarantine(db_session, "timesheets", rejections)
        assert count == 2

        records = db_session.query(QuarantineRecord).all()
        assert len(records) == 2
        assert records[0].source_table == "timesheets"
        assert records[0].check_name == "referential"

    def test_empty_rejections(self, db_session):
        count = load_quarantine(db_session, "timesheets", [])
        assert count == 0


class TestClearTable:

    def test_clears_all_rows(self, db_session):
        db_session.execute(
            Site.__table__.insert(),
            [
                {"site_id": "SITE-001", "site_name": "S", "client_name": "C", "is_active": True},
                {"site_id": "SITE-002", "site_name": "T", "client_name": "D", "is_active": True},
            ],
        )
        db_session.flush()
        assert db_session.query(Site).count() == 2

        clear_table(db_session, Site)
        assert db_session.query(Site).count() == 0
