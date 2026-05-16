"""
ETL pipeline orchestrator. Processes tables in FK order so sites/workers
are available as reference data for downstream FK checks.
"""

from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy.orm import Session

from app.etl.config import TABLE_CONFIGS, LOAD_ORDER
from app.etl.extract import extract_all
from app.etl.checks import run_all_checks
from app.etl.loader import load_clean_rows, load_quarantine, clear_table
from app.models.tables import (
    Timesheet, Allowance, OvertimeRule, ChargeRate, PayRate,
    Worker, Site, DailyMargin, QuarantineRecord,
)


@dataclass
class PipelineResult:
    tables_loaded: dict[str, int] = field(default_factory=dict)
    tables_quarantined: dict[str, int] = field(default_factory=dict)
    total_loaded: int = 0
    total_quarantined: int = 0
    errors: list[str] = field(default_factory=list)


# Clear children before parents to avoid FK violations
_CLEAR_ORDER = [
    DailyMargin, Timesheet, Allowance, OvertimeRule,
    ChargeRate, PayRate, Worker, Site, QuarantineRecord,
]


def run_pipeline(
    data_dir: Path,
    session: Session,
    dry_run: bool = False,
    append: bool = False,
    reference_date=None,
) -> PipelineResult:
    """Run the full ETL: extract CSVs, validate, load into DB."""
    result = PipelineResult()

    print("Extracting CSVs...")
    try:
        raw_dfs = extract_all(data_dir)
    except FileNotFoundError as e:
        result.errors.append(str(e))
        return result

    for name, df in raw_dfs.items():
        print(f"  {name}: {len(df)} rows read")

    if dry_run:
        print("\n--- DRY RUN: running checks only, no database writes ---\n")
    elif append:
        print("\nAppending to existing data (no clear)...")
    else:
        print("\nClearing existing data...")
        for model in _CLEAR_ORDER:
            clear_table(session, model)
        session.commit()

    # Keep track of clean dfs so later tables can do FK checks against them
    clean_dfs: dict[str, object] = {}

    for table_name in LOAD_ORDER:
        config = TABLE_CONFIGS[table_name]
        df = raw_dfs[table_name]

        print(f"\nProcessing {table_name}...")

        reference_dfs = {}
        if "sites" in clean_dfs:
            reference_dfs["sites"] = clean_dfs["sites"]
        if "workers" in clean_dfs:
            reference_dfs["workers"] = clean_dfs["workers"]

        clean_df, rejections = run_all_checks(
            df, config,
            reference_dfs=reference_dfs if reference_dfs else None,
            reference_date=reference_date,
        )

        clean_dfs[table_name] = clean_df

        print(f"  Clean: {len(clean_df)} rows")
        if rejections:
            print(f"  Quarantined: {len(rejections)} rows")
            for r in rejections[:5]:
                print(f"    - [{r['check_name']}] {r['failure_reason']}")
            if len(rejections) > 5:
                print(f"    ... and {len(rejections) - 5} more")

        if not dry_run:
            loaded = load_clean_rows(session, config, clean_df)
            result.tables_loaded[table_name] = loaded

            quarantined = load_quarantine(session, table_name, rejections)
            result.tables_quarantined[table_name] = quarantined

            session.commit()
        else:
            result.tables_loaded[table_name] = len(clean_df)
            result.tables_quarantined[table_name] = len(rejections)

    result.total_loaded = sum(result.tables_loaded.values())
    result.total_quarantined = sum(result.tables_quarantined.values())

    print(f"\n{'=' * 50}")
    print(f"{'DRY RUN ' if dry_run else ''}Pipeline complete")
    print(f"  Total loaded:      {result.total_loaded}")
    print(f"  Total quarantined: {result.total_quarantined}")
    print(f"{'=' * 50}")

    return result
