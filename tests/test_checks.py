"""Tests for the 7 data quality checks."""

import sys
import os
from datetime import date

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.etl.checks import (
    check_not_null,
    check_types,
    check_range,
    check_uniqueness,
    check_referential,
    check_temporal_overlap,
    check_freshness,
    run_all_checks,
)
from app.etl.config import (
    TIMESHEETS_CONFIG,
    PAY_RATES_CONFIG,
    OVERTIME_RULES_CONFIG,
    ALLOWANCES_CONFIG,
)


class TestNotNull:

    def test_rejects_missing_hours(self):
        df = pd.DataFrame([
            {"worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": date(2025, 10, 1), "hours_worked": None, "shift_type": "weekday"},
        ])
        clean, rejects = check_not_null(df, TIMESHEETS_CONFIG)
        assert len(clean) == 0
        assert len(rejects) == 1
        assert "hours_worked" in rejects[0]["failure_reason"]

    def test_allows_nullable_role_in_overtime_rules(self):
        df = pd.DataFrame([
            {"site_id": "SITE-001", "role": None, "day_type": "weekday", "multiplier": 1.0, "valid_from": date(2025, 9, 1), "valid_to": date(2026, 4, 30)},
        ])
        clean, rejects = check_not_null(df, OVERTIME_RULES_CONFIG)
        assert len(clean) == 1
        assert len(rejects) == 0

    def test_allows_nullable_role_in_allowances(self):
        df = pd.DataFrame([
            {"site_id": "SITE-001", "role": None, "allowance_type": "travel", "daily_amount": 20.0, "valid_from": date(2025, 9, 1), "valid_to": date(2026, 4, 30)},
        ])
        clean, rejects = check_not_null(df, ALLOWANCES_CONFIG)
        assert len(clean) == 1
        assert len(rejects) == 0

    def test_keeps_complete_rows(self):
        df = pd.DataFrame([
            {"worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": date(2025, 10, 1), "hours_worked": 10.0, "shift_type": "weekday"},
            {"worker_id": "WRK-0002", "site_id": "SITE-001", "work_date": date(2025, 10, 1), "hours_worked": 8.0, "shift_type": "weekday"},
        ])
        clean, rejects = check_not_null(df, TIMESHEETS_CONFIG)
        assert len(clean) == 2
        assert len(rejects) == 0


class TestTypeCheck:

    def test_rejects_bad_date(self):
        df = pd.DataFrame([
            {"worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": "not-a-date", "hours_worked": 10.0, "shift_type": "weekday"},
        ])
        clean, rejects = check_types(df, TIMESHEETS_CONFIG)
        assert len(clean) == 0
        assert len(rejects) == 1
        assert "type error" in rejects[0]["failure_reason"].lower()

    def test_accepts_valid_dates(self):
        df = pd.DataFrame([
            {"worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": date(2025, 10, 1), "hours_worked": 10.0, "shift_type": "weekday"},
        ])
        clean, rejects = check_types(df, TIMESHEETS_CONFIG)
        assert len(clean) == 1
        assert len(rejects) == 0

    def test_allows_null_valid_to(self):
        df = pd.DataFrame([
            {"rate_id": 1, "worker_id": "WRK-0001", "role": "Labourer", "site_id": "SITE-001", "hourly_rate": 18.50, "currency": "GBP", "valid_from": date(2025, 9, 1), "valid_to": None},
        ])
        clean, rejects = check_types(df, PAY_RATES_CONFIG)
        assert len(clean) == 1
        assert len(rejects) == 0


class TestRangeCheck:

    def test_rejects_hours_over_16(self):
        df = pd.DataFrame([
            {"worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": date(2025, 10, 1), "hours_worked": 18.5, "shift_type": "weekday"},
        ])
        clean, rejects = check_range(df, TIMESHEETS_CONFIG)
        assert len(clean) == 0
        assert len(rejects) == 1
        assert "hours_worked=18.5" in rejects[0]["failure_reason"]

    def test_rejects_rate_under_5(self):
        df = pd.DataFrame([
            {"rate_id": 1, "worker_id": "WRK-0001", "role": "Labourer", "site_id": "SITE-001", "hourly_rate": 3.50, "currency": "GBP", "valid_from": date(2025, 9, 1), "valid_to": date(2026, 4, 30)},
        ])
        clean, rejects = check_range(df, PAY_RATES_CONFIG)
        assert len(clean) == 0
        assert len(rejects) == 1

    def test_rejects_rate_over_100(self):
        df = pd.DataFrame([
            {"rate_id": 1, "worker_id": "WRK-0001", "role": "Labourer", "site_id": "SITE-001", "hourly_rate": 150.0, "currency": "GBP", "valid_from": date(2025, 9, 1), "valid_to": date(2026, 4, 30)},
        ])
        clean, rejects = check_range(df, PAY_RATES_CONFIG)
        assert len(clean) == 0
        assert len(rejects) == 1

    def test_accepts_valid_hours(self):
        df = pd.DataFrame([
            {"worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": date(2025, 10, 1), "hours_worked": 10.0, "shift_type": "weekday"},
        ])
        clean, rejects = check_range(df, TIMESHEETS_CONFIG)
        assert len(clean) == 1
        assert len(rejects) == 0

    def test_accepts_boundary_value(self):
        df = pd.DataFrame([
            {"worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": date(2025, 10, 1), "hours_worked": 16.0, "shift_type": "weekday"},
        ])
        clean, rejects = check_range(df, TIMESHEETS_CONFIG)
        assert len(clean) == 1


class TestUniqueness:

    def test_rejects_duplicate_timesheet(self):
        df = pd.DataFrame([
            {"worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": date(2025, 10, 1), "hours_worked": 10.0, "shift_type": "weekday"},
            {"worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": date(2025, 10, 1), "hours_worked": 8.0, "shift_type": "weekday"},
        ])
        clean, rejects = check_uniqueness(df, TIMESHEETS_CONFIG)
        assert len(clean) == 1
        assert len(rejects) == 1
        assert "Duplicate" in rejects[0]["failure_reason"]

    def test_keeps_first_of_duplicates(self):
        df = pd.DataFrame([
            {"worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": date(2025, 10, 1), "hours_worked": 10.0, "shift_type": "weekday"},
            {"worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": date(2025, 10, 1), "hours_worked": 8.0, "shift_type": "weekday"},
        ])
        clean, _ = check_uniqueness(df, TIMESHEETS_CONFIG)
        assert clean.iloc[0]["hours_worked"] == 10.0

    def test_different_shifts_not_duplicate(self):
        df = pd.DataFrame([
            {"worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": date(2025, 10, 1), "hours_worked": 10.0, "shift_type": "weekday"},
            {"worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": date(2025, 10, 1), "hours_worked": 4.0, "shift_type": "night"},
        ])
        clean, rejects = check_uniqueness(df, TIMESHEETS_CONFIG)
        assert len(clean) == 2
        assert len(rejects) == 0


class TestReferential:

    def test_rejects_unknown_worker(self, sample_workers_df):
        df = pd.DataFrame([
            {"worker_id": "WRK-9999", "site_id": "SITE-001", "work_date": date(2025, 10, 1), "hours_worked": 10.0, "shift_type": "weekday"},
        ])
        ref = {"workers": sample_workers_df, "sites": pd.DataFrame([{"site_id": "SITE-001"}])}
        clean, rejects = check_referential(df, TIMESHEETS_CONFIG, ref)
        assert len(clean) == 0
        assert "WRK-9999" in rejects[0]["failure_reason"]

    def test_rejects_unknown_site(self, sample_sites_df):
        df = pd.DataFrame([
            {"worker_id": "WRK-0001", "site_id": "SITE-999", "work_date": date(2025, 10, 1), "hours_worked": 10.0, "shift_type": "weekday"},
        ])
        ref = {"workers": pd.DataFrame([{"worker_id": "WRK-0001"}]), "sites": sample_sites_df}
        clean, rejects = check_referential(df, TIMESHEETS_CONFIG, ref)
        assert len(clean) == 0
        assert "SITE-999" in rejects[0]["failure_reason"]

    def test_accepts_known_references(self, sample_workers_df, sample_sites_df):
        df = pd.DataFrame([
            {"worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": date(2025, 10, 1), "hours_worked": 10.0, "shift_type": "weekday"},
        ])
        ref = {"workers": sample_workers_df, "sites": sample_sites_df}
        clean, rejects = check_referential(df, TIMESHEETS_CONFIG, ref)
        assert len(clean) == 1
        assert len(rejects) == 0


class TestTemporalOverlap:

    def test_detects_overlap(self):
        df = pd.DataFrame([
            {"rate_id": 1, "worker_id": "WRK-0001", "role": "Labourer", "site_id": "SITE-001", "hourly_rate": 18.0, "currency": "GBP", "valid_from": date(2025, 9, 1), "valid_to": date(2025, 12, 31)},
            {"rate_id": 2, "worker_id": "WRK-0001", "role": "Labourer", "site_id": "SITE-001", "hourly_rate": 20.0, "currency": "GBP", "valid_from": date(2025, 12, 1), "valid_to": date(2026, 4, 30)},
        ])
        clean, rejects = check_temporal_overlap(df, PAY_RATES_CONFIG)
        assert len(clean) == 1
        assert len(rejects) == 1
        assert "overlap" in rejects[0]["failure_reason"].lower()

    def test_allows_adjacent_periods(self):
        df = pd.DataFrame([
            {"rate_id": 1, "worker_id": "WRK-0001", "role": "Labourer", "site_id": "SITE-001", "hourly_rate": 18.0, "currency": "GBP", "valid_from": date(2025, 9, 1), "valid_to": date(2025, 12, 31)},
            {"rate_id": 2, "worker_id": "WRK-0001", "role": "Labourer", "site_id": "SITE-001", "hourly_rate": 20.0, "currency": "GBP", "valid_from": date(2026, 1, 1), "valid_to": date(2026, 4, 30)},
        ])
        clean, rejects = check_temporal_overlap(df, PAY_RATES_CONFIG)
        assert len(clean) == 2
        assert len(rejects) == 0

    def test_null_valid_to_means_open_ended(self):
        df = pd.DataFrame([
            {"rate_id": 1, "worker_id": "WRK-0001", "role": "Labourer", "site_id": "SITE-001", "hourly_rate": 18.0, "currency": "GBP", "valid_from": date(2025, 9, 1), "valid_to": None},
            {"rate_id": 2, "worker_id": "WRK-0001", "role": "Labourer", "site_id": "SITE-001", "hourly_rate": 20.0, "currency": "GBP", "valid_from": date(2026, 1, 1), "valid_to": date(2026, 4, 30)},
        ])
        clean, rejects = check_temporal_overlap(df, PAY_RATES_CONFIG)
        assert len(clean) == 1
        assert len(rejects) == 1

    def test_different_groups_no_overlap(self):
        df = pd.DataFrame([
            {"rate_id": 1, "worker_id": "WRK-0001", "role": "Labourer", "site_id": "SITE-001", "hourly_rate": 18.0, "currency": "GBP", "valid_from": date(2025, 9, 1), "valid_to": date(2026, 4, 30)},
            {"rate_id": 2, "worker_id": "WRK-0002", "role": "Labourer", "site_id": "SITE-001", "hourly_rate": 20.0, "currency": "GBP", "valid_from": date(2025, 9, 1), "valid_to": date(2026, 4, 30)},
        ])
        clean, rejects = check_temporal_overlap(df, PAY_RATES_CONFIG)
        assert len(clean) == 2
        assert len(rejects) == 0


class TestFreshness:

    def test_flags_old_date(self):
        df = pd.DataFrame([
            {"worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": date(2024, 1, 15), "hours_worked": 10.0, "shift_type": "weekday"},
        ])
        clean, rejects = check_freshness(df, TIMESHEETS_CONFIG, reference_date=date(2026, 4, 2))
        assert len(clean) == 0
        assert "365 days old" in rejects[0]["failure_reason"]

    def test_flags_future_date(self):
        df = pd.DataFrame([
            {"worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": date(2026, 6, 15), "hours_worked": 10.0, "shift_type": "weekday"},
        ])
        clean, rejects = check_freshness(df, TIMESHEETS_CONFIG, reference_date=date(2026, 4, 2))
        assert len(clean) == 0
        assert "future" in rejects[0]["failure_reason"]

    def test_accepts_recent_date(self):
        df = pd.DataFrame([
            {"worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": date(2026, 3, 15), "hours_worked": 10.0, "shift_type": "weekday"},
        ])
        clean, rejects = check_freshness(df, TIMESHEETS_CONFIG, reference_date=date(2026, 4, 2))
        assert len(clean) == 1
        assert len(rejects) == 0


class TestRunAllChecks:

    def test_chains_checks_on_mixed_data(self, sample_sites_df, sample_workers_df):
        df = pd.DataFrame([
            {"worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": date(2025, 10, 1), "hours_worked": 10.0, "shift_type": "weekday"},
            {"worker_id": "WRK-0002", "site_id": "SITE-001", "work_date": date(2025, 10, 1), "hours_worked": None, "shift_type": "weekday"},
            {"worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": date(2025, 10, 2), "hours_worked": 20.0, "shift_type": "weekday"},
        ])
        ref = {"workers": sample_workers_df, "sites": sample_sites_df}
        clean, rejects = run_all_checks(
            df, TIMESHEETS_CONFIG,
            reference_dfs=ref,
            reference_date=date(2026, 4, 2),
        )
        assert len(clean) == 1
        assert len(rejects) == 2
        assert clean.iloc[0]["hours_worked"] == 10.0
