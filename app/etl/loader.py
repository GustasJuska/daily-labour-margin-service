"""
Load stage: bulk insert clean rows and quarantine rejected rows.
"""

import math

import pandas as pd
from sqlalchemy import insert
from sqlalchemy.orm import Session

from app.etl.config import TableConfig
from app.models.tables import QuarantineRecord


def _nan_to_none(records: list[dict]) -> list[dict]:
    """pandas uses NaN for missing values but SQLAlchemy needs None."""
    cleaned = []
    for record in records:
        cleaned.append({
            k: (None if (isinstance(v, float) and math.isnan(v)) or v is pd.NaT else v)
            for k, v in record.items()
        })
    return cleaned


def load_clean_rows(
    session: Session,
    config: TableConfig,
    clean_df: pd.DataFrame,
) -> int:
    """Insert clean rows into the target table. Returns row count."""
    if clean_df.empty:
        return 0

    df_to_insert = clean_df.drop(columns=config.drop_columns, errors="ignore")
    records = _nan_to_none(df_to_insert.to_dict(orient="records"))

    session.execute(insert(config.model_class), records)
    session.flush()

    return len(records)


def load_quarantine(
    session: Session,
    source_table: str,
    rejections: list[dict],
) -> int:
    """Insert rejected rows into the quarantine table. Returns row count."""
    if not rejections:
        return 0

    records = [
        {
            "source_table": source_table,
            "raw_data": r["raw_data"],
            "failure_reason": r["failure_reason"],
            "check_name": r.get("check_name"),
        }
        for r in rejections
    ]

    session.execute(insert(QuarantineRecord), records)
    session.flush()

    return len(records)


def clear_table(session: Session, model_class: type) -> None:
    """Delete all rows from a table."""
    session.query(model_class).delete()
    session.flush()
