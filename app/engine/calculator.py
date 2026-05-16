"""
Margin calculation engine.

For each timesheet row, looks up the temporally correct pay rate, charge rate,
overtime multiplier, and allowances, then aggregates to daily margin per site.
"""

from datetime import date
from decimal import Decimal

import pandas as pd
from sqlalchemy import text
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.models.tables import (
    Timesheet, PayRate, ChargeRate, OvertimeRule, Allowance,
    DailyMargin, Site,
)


def _temporal_merge(left: pd.DataFrame, right: pd.DataFrame,
                    join_cols: list[str], date_col: str = "work_date") -> pd.DataFrame:
    """Merge left with right using temporal validity (valid_from <= date <= valid_to)."""
    merged = left.merge(right, on=join_cols, how="left", suffixes=("", "_r"))

    # Filter to rows where work_date falls within the valid range
    valid_from_ok = merged["valid_from"] <= merged[date_col]
    valid_to_ok = merged["valid_to"].isna() | (merged["valid_to"] >= merged[date_col])
    merged = merged[valid_from_ok & valid_to_ok].copy()

    # Drop duplicates: if multiple rates match, keep the most recent valid_from
    merged = merged.sort_values("valid_from", ascending=False)
    merged = merged.drop_duplicates(subset=left.columns.tolist(), keep="first")

    return merged


def _load_table_to_df(session: Session, model, filters=None) -> pd.DataFrame:
    """Load a SQLAlchemy model's rows into a DataFrame."""
    query = session.query(model)
    if filters:
        for f in filters:
            query = query.filter(f)
    rows = query.all()
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([{c.name: getattr(r, c.name) for c in model.__table__.columns} for r in rows])


def calculate_margins(
    session: Session,
    site_id: str,
    start_date: date,
    end_date: date,
) -> dict:
    """
    Calculate daily margins for a single site over a date range.

    Returns {"rows_calculated": int, "warnings": list[str]}
    """
    warnings = []

    # Load timesheets for this site/date range
    ts_df = _load_table_to_df(session, Timesheet, [
        Timesheet.site_id == site_id,
        Timesheet.work_date >= start_date,
        Timesheet.work_date <= end_date,
    ])

    if ts_df.empty:
        return {"rows_calculated": 0, "warnings": ["No timesheets found"]}

    # Load reference tables for this site
    pay_df = _load_table_to_df(session, PayRate, [PayRate.site_id == site_id])
    charge_df = _load_table_to_df(session, ChargeRate, [ChargeRate.site_id == site_id])
    ot_df = _load_table_to_df(session, OvertimeRule, [OvertimeRule.site_id == site_id])
    allow_df = _load_table_to_df(session, Allowance, [Allowance.site_id == site_id])

    # Join timesheets to pay rates
    if pay_df.empty:
        warnings.append(f"No pay rates found for site {site_id}")
        return {"rows_calculated": 0, "warnings": warnings}

    pay_cols = ["worker_id", "site_id"]
    pay_subset = pay_df[["worker_id", "site_id", "role", "hourly_rate", "valid_from", "valid_to"]].copy()
    pay_subset = pay_subset.rename(columns={"hourly_rate": "pay_rate", "role": "worker_role"})

    merged = _temporal_merge(ts_df, pay_subset, join_cols=pay_cols)

    missing_pay = len(ts_df) - len(merged)
    if missing_pay > 0:
        warnings.append(f"{missing_pay} timesheet rows had no matching pay rate")

    if merged.empty:
        return {"rows_calculated": 0, "warnings": warnings}

    # Clean up temporal columns from pay rate merge
    merged = merged.drop(columns=["valid_from", "valid_to"], errors="ignore")

    # Join to overtime rules
    if not ot_df.empty:
        ot_subset = ot_df[["site_id", "day_type", "multiplier", "valid_from", "valid_to"]].copy()
        # Match shift_type to day_type
        merged = merged.rename(columns={"shift_type": "day_type"})
        merged = _temporal_merge(merged, ot_subset, join_cols=["site_id", "day_type"])
        merged = merged.drop(columns=["valid_from", "valid_to"], errors="ignore")
        merged = merged.rename(columns={"day_type": "shift_type"})
    else:
        merged["multiplier"] = 1.0
        warnings.append(f"No overtime rules for site {site_id}, defaulting to 1.0x")

    # Fill any rows that didn't match an overtime rule with 1.0
    merged["multiplier"] = merged["multiplier"].fillna(Decimal("1.0"))

    # Join to charge rates
    if not charge_df.empty:
        charge_subset = charge_df[["site_id", "role", "hourly_rate", "valid_from", "valid_to"]].copy()
        charge_subset = charge_subset.rename(columns={"hourly_rate": "charge_rate", "role": "worker_role"})
        merged = _temporal_merge(merged, charge_subset, join_cols=["site_id", "worker_role"])
        merged = merged.drop(columns=["valid_from", "valid_to"], errors="ignore")
    else:
        warnings.append(f"No charge rates for site {site_id}")
        return {"rows_calculated": 0, "warnings": warnings}

    missing_charge = merged["charge_rate"].isna().sum()
    if missing_charge > 0:
        warnings.append(f"{missing_charge} rows had no matching charge rate")
        merged = merged.dropna(subset=["charge_rate"])

    if merged.empty:
        return {"rows_calculated": 0, "warnings": warnings}

    # Calculate per-row cost and revenue
    merged["row_cost"] = merged["hours_worked"] * merged["pay_rate"] * merged["multiplier"]
    merged["row_revenue"] = merged["hours_worked"] * merged["charge_rate"] * merged["multiplier"]

    # Allowances are daily flat amounts (one per worker per day, applied once regardless of shift count)
    if not allow_df.empty:
        # For each unique (worker, date), sum up applicable allowances
        worker_days = merged[["worker_id", "work_date", "worker_role"]].drop_duplicates(
            subset=["worker_id", "work_date"]
        )

        allow_subset = allow_df[["site_id", "role", "allowance_type", "daily_amount", "valid_from", "valid_to"]].copy()

        # Cross join worker_days with allowances, then filter by temporal validity and role
        worker_days["_key"] = 1
        allow_subset["_key"] = 1
        cross = worker_days.merge(allow_subset, on="_key").drop(columns=["_key"])

        # Temporal filter
        valid_from_ok = cross["valid_from"] <= cross["work_date"]
        valid_to_ok = cross["valid_to"].isna() | (cross["valid_to"] >= cross["work_date"])
        cross = cross[valid_from_ok & valid_to_ok]

        # Role filter: allowance applies if allowance role is NULL or matches worker role
        role_ok = cross["role"].isna() | (cross["role"] == cross["worker_role"])
        cross = cross[role_ok]

        # Sum allowances per worker per day
        if not cross.empty:
            daily_allow = cross.groupby(["worker_id", "work_date"])["daily_amount"].sum().reset_index()
            daily_allow = daily_allow.rename(columns={"daily_amount": "worker_allowance"})
        else:
            daily_allow = pd.DataFrame(columns=["worker_id", "work_date", "worker_allowance"])
    else:
        daily_allow = pd.DataFrame(columns=["worker_id", "work_date", "worker_allowance"])

    # Aggregate per site per day
    daily = merged.groupby("work_date").agg(
        total_hours_cost=("row_cost", "sum"),
        total_revenue=("row_revenue", "sum"),
        worker_count=("worker_id", "nunique"),
        total_hours=("hours_worked", "sum"),
    ).reset_index()

    # Add allowance costs per day
    if not daily_allow.empty:
        allow_per_day = daily_allow.groupby("work_date")["worker_allowance"].sum().reset_index()
        allow_per_day = allow_per_day.rename(columns={"worker_allowance": "total_allowances"})
        daily = daily.merge(allow_per_day, on="work_date", how="left")
        daily["total_allowances"] = daily["total_allowances"].fillna(0)
    else:
        daily["total_allowances"] = 0

    daily["total_cost"] = daily["total_hours_cost"] + daily["total_allowances"]
    daily["margin_amount"] = daily["total_revenue"] - daily["total_cost"]
    daily["margin_pct"] = daily.apply(
        lambda r: round(float(r["margin_amount"]) / float(r["total_revenue"]) * 100, 2)
        if float(r["total_revenue"]) > 0 else None,
        axis=1,
    )

    # Upsert into daily_margins
    rows_to_upsert = []
    for _, row in daily.iterrows():
        warn_str = "; ".join(warnings) if warnings else None
        rows_to_upsert.append({
            "site_id": site_id,
            "work_date": row["work_date"],
            "total_cost": round(float(row["total_cost"]), 2),
            "total_revenue": round(float(row["total_revenue"]), 2),
            "margin_amount": round(float(row["margin_amount"]), 2),
            "margin_pct": row["margin_pct"],
            "worker_count": int(row["worker_count"]),
            "total_hours": round(float(row["total_hours"]), 2),
            "warnings": warn_str,
        })

    if rows_to_upsert:
        stmt = pg_insert(DailyMargin).values(rows_to_upsert)
        stmt = stmt.on_conflict_do_update(
            constraint="uq_daily_margins_one_per_site_day",
            set_={
                "total_cost": stmt.excluded.total_cost,
                "total_revenue": stmt.excluded.total_revenue,
                "margin_amount": stmt.excluded.margin_amount,
                "margin_pct": stmt.excluded.margin_pct,
                "worker_count": stmt.excluded.worker_count,
                "total_hours": stmt.excluded.total_hours,
                "warnings": stmt.excluded.warnings,
            },
        )
        session.execute(stmt)
        session.flush()

    return {"rows_calculated": len(rows_to_upsert), "warnings": warnings}


def calculate_all_margins(
    session: Session,
    start_date: date,
    end_date: date,
) -> dict:
    """Calculate margins for all active sites. Returns summary stats."""
    sites = session.query(Site).filter(Site.is_active == True).all()
    total_rows = 0
    all_warnings = []

    for site in sites:
        print(f"  Calculating {site.site_id} ({site.site_name})...")
        result = calculate_margins(session, site.site_id, start_date, end_date)
        total_rows += result["rows_calculated"]
        for w in result["warnings"]:
            all_warnings.append(f"{site.site_id}: {w}")
        print(f"    {result['rows_calculated']} days calculated")

    session.commit()

    print(f"\nDone: {total_rows} daily margin rows across {len(sites)} sites")
    if all_warnings:
        print(f"Warnings ({len(all_warnings)}):")
        for w in all_warnings[:10]:
            print(f"  - {w}")
        if len(all_warnings) > 10:
            print(f"  ... and {len(all_warnings) - 10} more")

    return {
        "total_rows": total_rows,
        "sites_processed": len(sites),
        "warnings": all_warnings,
    }
