"""
Extract stage: reads CSV files into pandas DataFrames with correct dtypes.
"""

from pathlib import Path

import pandas as pd

from app.etl.config import TableConfig, TABLE_CONFIGS


def read_csv(file_path: Path, config: TableConfig) -> pd.DataFrame:
    """Read a single CSV into a DataFrame with proper date parsing and ID types."""

    # Keep ID columns as strings so pandas doesn't mess with them
    dtype_overrides: dict[str, str] = {}
    for col in ["site_id", "worker_id"]:
        if col in config.required_columns or col in [
            fk.column for fk in config.fk_checks
        ]:
            dtype_overrides[col] = str

    df = pd.read_csv(
        file_path,
        dtype=dtype_overrides,
        parse_dates=config.date_columns if config.date_columns else False,
    )

    # pandas gives us Timestamps, but we need datetime.date objects
    for col in config.date_columns:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce").dt.date

    return df


def extract_all(data_dir: Path) -> dict[str, pd.DataFrame]:
    """Read all 7 CSVs from a directory. Returns {table_name: DataFrame}."""
    results: dict[str, pd.DataFrame] = {}

    for table_name, config in TABLE_CONFIGS.items():
        file_path = data_dir / config.csv_filename
        if not file_path.exists():
            raise FileNotFoundError(f"Expected CSV not found: {file_path}")
        results[table_name] = read_csv(file_path, config)

    return results
