"""
Data quality checks for the ETL pipeline.

Each check takes a DataFrame + config and returns (clean_df, rejections).
Rejections are dicts with raw_data, failure_reason, and check_name.
"""

from datetime import date, timedelta

import pandas as pd

from app.etl.config import TableConfig

CheckResult = tuple[pd.DataFrame, list[dict]]


def _make_rejection(row: pd.Series, reason: str, check_name: str) -> dict:
    """Turn a bad row into a quarantine record."""
    raw = {}
    for k, v in row.items():
        if isinstance(v, date):
            raw[k] = v.isoformat()
        elif pd.isna(v):
            raw[k] = None
        else:
            raw[k] = v
    return {
        "raw_data": raw,
        "failure_reason": reason,
        "check_name": check_name,
    }


def check_not_null(df: pd.DataFrame, config: TableConfig) -> CheckResult:
    """Reject rows missing any required field."""
    if not config.required_columns:
        return df, []

    mask = df[config.required_columns].isna().any(axis=1)
    bad = df[mask]
    clean = df[~mask]

    rejections = []
    for _, row in bad.iterrows():
        missing = [c for c in config.required_columns if pd.isna(row[c])]
        rejections.append(_make_rejection(
            row,
            f"Missing required field(s): {', '.join(missing)}",
            "not_null",
        ))

    return clean.reset_index(drop=True), rejections


def check_types(df: pd.DataFrame, config: TableConfig) -> CheckResult:
    """Reject rows where dates didn't parse or numerics aren't numeric."""
    rejections = []
    bad_indices = set()

    for col in config.date_columns:
        if col not in df.columns:
            continue
        for idx, val in df[col].items():
            if pd.isna(val):
                continue
            if not isinstance(val, date):
                bad_indices.add(idx)
                rejections.append(_make_rejection(
                    df.loc[idx],
                    f"Type error: {col}={val!r} is not a valid date",
                    "type_check",
                ))

    numeric_cols = list(config.range_checks.keys())
    for col in numeric_cols:
        if col not in df.columns:
            continue
        non_null = df[col].dropna()
        non_numeric = non_null[~non_null.apply(lambda x: isinstance(x, (int, float)))]
        for idx in non_numeric.index:
            if idx not in bad_indices:
                bad_indices.add(idx)
                rejections.append(_make_rejection(
                    df.loc[idx],
                    f"Type error: {col}={df.loc[idx, col]!r} is not numeric",
                    "type_check",
                ))

    clean = df.drop(index=bad_indices).reset_index(drop=True)
    return clean, rejections


def check_range(df: pd.DataFrame, config: TableConfig) -> CheckResult:
    """Reject rows where values fall outside allowed bounds."""
    if not config.range_checks:
        return df, []

    rejections = []
    bad_indices = set()

    for col, (lo, hi) in config.range_checks.items():
        if col not in df.columns:
            continue
        out_of_range = df[(df[col] < lo) | (df[col] > hi)]
        for idx, row in out_of_range.iterrows():
            if idx not in bad_indices:
                bad_indices.add(idx)
                rejections.append(_make_rejection(
                    row,
                    f"{col}={row[col]} out of range [{lo}, {hi}]",
                    "range_check",
                ))

    clean = df.drop(index=bad_indices).reset_index(drop=True)
    return clean, rejections


def check_uniqueness(df: pd.DataFrame, config: TableConfig) -> CheckResult:
    """Reject duplicate rows, keeping the first occurrence."""
    if not config.uniqueness_key:
        return df, []

    dupes = df.duplicated(subset=config.uniqueness_key, keep="first")
    bad = df[dupes]
    clean = df[~dupes]

    rejections = []
    for _, row in bad.iterrows():
        key_vals = ", ".join(f"{c}={row[c]}" for c in config.uniqueness_key)
        rejections.append(_make_rejection(
            row,
            f"Duplicate: {key_vals}",
            "uniqueness",
        ))

    return clean.reset_index(drop=True), rejections


def check_referential(
    df: pd.DataFrame,
    config: TableConfig,
    reference_dfs: dict[str, pd.DataFrame],
) -> CheckResult:
    """Reject rows that reference non-existent workers or sites."""
    if not config.fk_checks:
        return df, []

    rejections = []
    bad_indices = set()

    for fk in config.fk_checks:
        if fk.reference_table not in reference_dfs:
            continue
        ref_df = reference_dfs[fk.reference_table]
        valid_ids = set(ref_df[fk.reference_column])
        missing = df[~df[fk.column].isin(valid_ids)]

        for idx, row in missing.iterrows():
            if idx not in bad_indices:
                bad_indices.add(idx)
                rejections.append(_make_rejection(
                    row,
                    f"Referential integrity: {fk.column}={row[fk.column]} "
                    f"not found in {fk.reference_table}",
                    "referential",
                ))

    clean = df.drop(index=bad_indices).reset_index(drop=True)
    return clean, rejections


def check_temporal_overlap(df: pd.DataFrame, config: TableConfig) -> CheckResult:
    """Reject rate rows with overlapping date ranges within the same group."""
    if not config.temporal or not config.temporal_group_cols:
        return df, []

    rejections = []
    bad_indices = set()

    for _, group in df.groupby(config.temporal_group_cols):
        sorted_group = group.sort_values("valid_from")
        has_prev = False
        prev_to = None
        prev_from = None

        for idx, row in sorted_group.iterrows():
            current_from = row["valid_from"]

            if has_prev and current_from is not None:
                # NULL valid_to = open-ended, so anything after it overlaps
                if prev_to is None or pd.isna(prev_to) or current_from <= prev_to:
                    bad_indices.add(idx)
                    group_key = ", ".join(
                        f"{c}={row[c]}" for c in config.temporal_group_cols
                    )
                    rejections.append(_make_rejection(
                        row,
                        f"Temporal overlap: {group_key}: "
                        f"period starting {current_from} overlaps with "
                        f"previous period {prev_from} to {prev_to}",
                        "temporal_overlap",
                    ))
                    continue

            has_prev = True
            prev_to = row["valid_to"]
            prev_from = row["valid_from"]

    clean = df.drop(index=bad_indices).reset_index(drop=True)
    return clean, rejections


def check_freshness(
    df: pd.DataFrame,
    config: TableConfig,
    reference_date: date | None = None,
) -> CheckResult:
    """Flag rows with dates that are too old (>365 days) or too far in the future (>30 days)."""
    ref = reference_date or date.today()
    old_cutoff = ref - timedelta(days=365)
    future_cutoff = ref + timedelta(days=30)

    date_col = "work_date" if "work_date" in df.columns else "valid_from"
    if date_col not in df.columns:
        return df, []

    rejections = []
    bad_indices = set()

    for idx, row in df.iterrows():
        val = row[date_col]
        if pd.isna(val):
            continue
        if val < old_cutoff:
            bad_indices.add(idx)
            rejections.append(_make_rejection(
                row,
                f"Freshness warning: {date_col}={val} is more than 365 days old",
                "freshness",
            ))
        elif val > future_cutoff:
            bad_indices.add(idx)
            rejections.append(_make_rejection(
                row,
                f"Freshness warning: {date_col}={val} is more than 30 days in the future",
                "freshness",
            ))

    clean = df.drop(index=bad_indices).reset_index(drop=True)
    return clean, rejections


def run_all_checks(
    df: pd.DataFrame,
    config: TableConfig,
    reference_dfs: dict[str, pd.DataFrame] | None = None,
    reference_date: date | None = None,
) -> CheckResult:
    """Run all checks in sequence. Each check gets the surviving rows from the last one."""
    all_rejections: list[dict] = []

    df, rejects = check_not_null(df, config)
    all_rejections.extend(rejects)

    df, rejects = check_types(df, config)
    all_rejections.extend(rejects)

    df, rejects = check_range(df, config)
    all_rejections.extend(rejects)

    df, rejects = check_uniqueness(df, config)
    all_rejections.extend(rejects)

    if reference_dfs:
        df, rejects = check_referential(df, config, reference_dfs)
        all_rejections.extend(rejects)

    df, rejects = check_temporal_overlap(df, config)
    all_rejections.extend(rejects)

    df, rejects = check_freshness(df, config, reference_date)
    all_rejections.extend(rejects)

    return df, all_rejections
