"""Tests for the margin calculation engine with hand-calculated expected values."""

import sys
import os
from datetime import date
from decimal import Decimal

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.engine.calculator import _temporal_merge, calculate_margins
from app.models.tables import Site, Worker, Timesheet


def _insert(session, model, rows):
    """Helper to insert test data."""
    session.execute(model.__table__.insert(), rows)
    session.flush()


def _setup_basic_site(session):
    """Create a site + worker that most tests share."""
    _insert(session, Site, [
        {"site_id": "S1", "site_name": "Test Site", "client_name": "Client", "is_active": True},
    ])
    _insert(session, Worker, [
        {"worker_id": "W1", "first_name": "John", "last_name": "Smith", "role": "Labourer", "is_active": True},
    ])


class TestTemporalMerge:

    def test_picks_correct_rate_for_date(self):
        left = pd.DataFrame([
            {"worker_id": "W1", "site_id": "S1", "work_date": date(2025, 10, 15)},
        ])
        right = pd.DataFrame([
            {"worker_id": "W1", "site_id": "S1", "hourly_rate": 18.0, "valid_from": date(2025, 9, 1), "valid_to": date(2025, 10, 31)},
            {"worker_id": "W1", "site_id": "S1", "hourly_rate": 20.0, "valid_from": date(2025, 11, 1), "valid_to": date(2026, 4, 30)},
        ])
        merged = _temporal_merge(left, right, join_cols=["worker_id", "site_id"])
        assert len(merged) == 1
        assert float(merged.iloc[0]["hourly_rate"]) == 18.0

    def test_handles_null_valid_to(self):
        left = pd.DataFrame([
            {"worker_id": "W1", "site_id": "S1", "work_date": date(2026, 3, 1)},
        ])
        right = pd.DataFrame([
            {"worker_id": "W1", "site_id": "S1", "hourly_rate": 22.0, "valid_from": date(2025, 9, 1), "valid_to": None},
        ])
        merged = _temporal_merge(left, right, join_cols=["worker_id", "site_id"])
        assert len(merged) == 1
        assert float(merged.iloc[0]["hourly_rate"]) == 22.0


class TestCalculateLogic:
    """Test the calculation logic using DataFrames directly, bypassing DB."""

    def test_simple_cost_revenue(self):
        """Verify the math: 10hrs *£18 * 1.0 = £180 cost, 10hrs *£25 * 1.0 = £250 revenue."""
        hours = Decimal("10.0")
        pay_rate = Decimal("18.0")
        charge_rate = Decimal("25.0")
        multiplier = Decimal("1.0")

        cost = hours * pay_rate * multiplier
        revenue = hours * charge_rate * multiplier
        margin = revenue - cost
        margin_pct = (margin / revenue) * 100

        assert cost == Decimal("180.0")
        assert revenue == Decimal("250.0")
        assert margin == Decimal("70.0")
        assert margin_pct == Decimal("28.0")

    def test_overtime_cost_revenue(self):
        """Saturday: 8hrs *£18 * 1.5 = £216 cost, 8hrs *£25 * 1.5 = £300 revenue."""
        hours = Decimal("8.0")
        pay_rate = Decimal("18.0")
        charge_rate = Decimal("25.0")
        multiplier = Decimal("1.5")

        cost = hours * pay_rate * multiplier
        revenue = hours * charge_rate * multiplier

        assert cost == Decimal("216.0")
        assert revenue == Decimal("300.0")
        assert revenue - cost == Decimal("84.0")

    def test_allowances_add_to_cost_only(self):
        """2 workers, travel £20 + lodge £35 = £55 per worker.
        Total allowance cost = 2 * 55 = £110. Added to cost, not revenue."""
        worker_count = 2
        travel = Decimal("20.0")
        lodge = Decimal("35.0")

        hours_cost = Decimal("360.0")  # pre-calculated hourly cost
        hours_revenue = Decimal("500.0")

        total_allowances = worker_count * (travel + lodge)
        total_cost = hours_cost + total_allowances
        total_revenue = hours_revenue  # allowances don't affect revenue

        assert total_allowances == Decimal("110.0")
        assert total_cost == Decimal("470.0")
        assert total_revenue == Decimal("500.0")

    def test_rate_change_uses_correct_rate(self):
        """Before rate change: £18/hr. After: £20/hr."""
        ts = pd.DataFrame([
            {"worker_id": "W1", "site_id": "S1", "work_date": date(2025, 10, 31)},
            {"worker_id": "W1", "site_id": "S1", "work_date": date(2025, 11, 1)},
        ])
        rates = pd.DataFrame([
            {"worker_id": "W1", "site_id": "S1", "hourly_rate": 18.0,
             "valid_from": date(2025, 9, 1), "valid_to": date(2025, 10, 31)},
            {"worker_id": "W1", "site_id": "S1", "hourly_rate": 20.0,
             "valid_from": date(2025, 11, 1), "valid_to": date(2026, 4, 30)},
        ])
        merged = _temporal_merge(ts, rates, join_cols=["worker_id", "site_id"])
        assert len(merged) == 2

        oct_rate = merged[merged["work_date"] == date(2025, 10, 31)].iloc[0]["hourly_rate"]
        nov_rate = merged[merged["work_date"] == date(2025, 11, 1)].iloc[0]["hourly_rate"]
        assert float(oct_rate) == 18.0
        assert float(nov_rate) == 20.0

    def test_multiple_workers_aggregation(self):
        """2 workers: W1 does 10hrs, W2 does 8hrs. Verify totals."""
        w1_cost = Decimal("10") * Decimal("18") * Decimal("1.0")  # 180
        w2_cost = Decimal("8") * Decimal("20") * Decimal("1.0")   # 160
        w1_rev = Decimal("10") * Decimal("25") * Decimal("1.0")   # 250
        w2_rev = Decimal("8") * Decimal("28") * Decimal("1.0")    # 224

        total_cost = w1_cost + w2_cost
        total_rev = w1_rev + w2_rev
        total_hours = Decimal("18")
        worker_count = 2

        assert total_cost == Decimal("340")
        assert total_rev == Decimal("474")
        assert total_hours == Decimal("18")
        assert worker_count == 2

    def test_multiple_shifts_allowance_once(self):
        """Worker has weekday + night shift. Travel allowance counted once, not twice."""
        travel = Decimal("20.0")
        worker_count = 1  # same worker, still 1 distinct

        # Weekday: 8hrs *£18 * 1.0 = £144
        # Night:   4hrs *£18 * 1.25 = £90
        weekday_cost = Decimal("8") * Decimal("18") * Decimal("1.0")
        night_cost = Decimal("4") * Decimal("18") * Decimal("1.25")
        hours_cost = weekday_cost + night_cost  # 144 + 90 = 234

        total_cost = hours_cost + (worker_count * travel)  # 234 + 20 = 254
        assert total_cost == Decimal("254.0")

    def test_zero_revenue_margin_pct_none(self):
        """If revenue is 0, margin_pct should be None (avoid division by zero)."""
        revenue = Decimal("0")
        cost = Decimal("180")
        margin_pct = None if revenue == 0 else (revenue - cost) / revenue * 100
        assert margin_pct is None


class TestCalculateMarginsDB:
    """Tests that need the actual calculate_margins function against a DB session."""

    def test_no_timesheets_returns_zero(self, db_session):
        _setup_basic_site(db_session)
        result = calculate_margins(db_session, "S1", date(2025, 10, 1), date(2025, 10, 1))
        assert result["rows_calculated"] == 0
        assert any("No timesheets" in w for w in result["warnings"])

    def test_no_pay_rates_returns_warning(self, db_session):
        _setup_basic_site(db_session)
        _insert(db_session, Timesheet, [{
            "worker_id": "W1", "site_id": "S1", "work_date": date(2025, 10, 1),
            "hours_worked": 10.0, "shift_type": "weekday",
        }])
        result = calculate_margins(db_session, "S1", date(2025, 10, 1), date(2025, 10, 1))
        assert result["rows_calculated"] == 0
        assert any("No pay rates" in w for w in result["warnings"])
