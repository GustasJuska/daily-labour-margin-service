"""Tests for CSV extraction."""

import sys
import os
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.etl.extract import read_csv, extract_all
from app.etl.config import TABLE_CONFIGS


class TestReadCsv:

    def test_reads_sites(self, synthetic_data_dir):
        config = TABLE_CONFIGS["sites"]
        df = read_csv(synthetic_data_dir / "sites.csv", config)
        assert len(df) == 15
        assert "site_id" in df.columns
        assert pd.api.types.is_string_dtype(df["site_id"])

    def test_reads_timesheets(self, synthetic_data_dir):
        config = TABLE_CONFIGS["timesheets"]
        df = read_csv(synthetic_data_dir / "timesheets.csv", config)
        assert len(df) == 12012
        assert isinstance(df["work_date"].iloc[0], date)
        assert pd.api.types.is_numeric_dtype(df["hours_worked"])

    def test_reads_pay_rates(self, synthetic_data_dir):
        config = TABLE_CONFIGS["pay_rates"]
        df = read_csv(synthetic_data_dir / "pay_rates.csv", config)
        assert len(df) == 125
        assert isinstance(df["valid_from"].iloc[0], date)
        assert pd.api.types.is_numeric_dtype(df["hourly_rate"])

    def test_overtime_rules_null_role(self, synthetic_data_dir):
        config = TABLE_CONFIGS["overtime_rules"]
        df = read_csv(synthetic_data_dir / "overtime_rules.csv", config)
        assert len(df) == 60
        assert df["role"].isna().all()

    def test_allowances_null_role(self, synthetic_data_dir):
        config = TABLE_CONFIGS["allowances"]
        df = read_csv(synthetic_data_dir / "allowances.csv", config)
        assert len(df) == 24
        assert df["role"].isna().all()

    def test_worker_ids_are_strings(self, synthetic_data_dir):
        config = TABLE_CONFIGS["timesheets"]
        df = read_csv(synthetic_data_dir / "timesheets.csv", config)
        assert pd.api.types.is_string_dtype(df["worker_id"])
        assert df["worker_id"].iloc[0].startswith("WRK-")

    def test_site_ids_are_strings(self, synthetic_data_dir):
        config = TABLE_CONFIGS["sites"]
        df = read_csv(synthetic_data_dir / "sites.csv", config)
        assert pd.api.types.is_string_dtype(df["site_id"])
        assert df["site_id"].iloc[0].startswith("SITE-")


class TestExtractAll:

    def test_returns_all_seven_tables(self, synthetic_data_dir):
        results = extract_all(synthetic_data_dir)
        assert len(results) == 7
        expected = {"sites", "workers", "pay_rates", "charge_rates",
                    "overtime_rules", "allowances", "timesheets"}
        assert set(results.keys()) == expected

    def test_correct_row_counts(self, synthetic_data_dir):
        results = extract_all(synthetic_data_dir)
        assert len(results["sites"]) == 15
        assert len(results["workers"]) == 70
        assert len(results["pay_rates"]) == 125
        assert len(results["charge_rates"]) == 68
        assert len(results["overtime_rules"]) == 60
        assert len(results["allowances"]) == 24
        assert len(results["timesheets"]) == 12012

    def test_missing_csv_raises_error(self, tmp_path):
        with pytest.raises(FileNotFoundError, match="Expected CSV not found"):
            extract_all(tmp_path)
