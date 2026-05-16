"""All API endpoints."""

from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, desc
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.tables import Site, DailyMargin, QuarantineRecord, Timesheet

router = APIRouter()


@router.get("/sites")
def list_sites(db: Session = Depends(get_db)):
    """All sites with their latest margin summary."""
    sites = db.query(Site).filter(Site.is_active == True).all()
    results = []

    for site in sites:
        # Latest margin
        latest = (
            db.query(DailyMargin)
            .filter(DailyMargin.site_id == site.site_id)
            .order_by(desc(DailyMargin.work_date))
            .first()
        )

        # 7-day average
        from datetime import timedelta
        if latest:
            week_ago = latest.work_date - timedelta(days=7)
            avg = (
                db.query(func.avg(DailyMargin.margin_pct))
                .filter(
                    DailyMargin.site_id == site.site_id,
                    DailyMargin.work_date > week_ago,
                )
                .scalar()
            )
        else:
            avg = None

        margin_pct = float(latest.margin_pct) if latest and latest.margin_pct else 0
        if margin_pct >= 15:
            status = "green"
        elif margin_pct >= 5:
            status = "amber"
        else:
            status = "red"

        results.append({
            "site_id": site.site_id,
            "site_name": site.site_name,
            "client_name": site.client_name,
            "latest_date": str(latest.work_date) if latest else None,
            "latest_margin_pct": float(latest.margin_pct) if latest and latest.margin_pct else None,
            "avg_margin_pct_7d": round(float(avg), 2) if avg else None,
            "latest_worker_count": latest.worker_count if latest else 0,
            "status": status,
        })

    return results


@router.get("/margins/compare")
def compare_margins(
    sites: str = Query(..., description="Comma-separated site IDs"),
    start: date | None = Query(None),
    end: date | None = Query(None),
    db: Session = Depends(get_db),
):
    """Margins for multiple sites (for comparison chart)."""
    site_ids = [s.strip() for s in sites.split(",")]

    # Look up site names so the chart can show them instead of IDs
    site_names = {
        s.site_id: s.site_name
        for s in db.query(Site).filter(Site.site_id.in_(site_ids)).all()
    }

    query = db.query(DailyMargin).filter(DailyMargin.site_id.in_(site_ids))
    if start:
        query = query.filter(DailyMargin.work_date >= start)
    if end:
        query = query.filter(DailyMargin.work_date <= end)

    rows = query.order_by(DailyMargin.site_id, DailyMargin.work_date).all()

    # Group by site name (not ID)
    result = {}
    for r in rows:
        name = site_names.get(r.site_id, r.site_id)
        if name not in result:
            result[name] = []
        result[name].append({
            "work_date": str(r.work_date),
            "margin_pct": float(r.margin_pct) if r.margin_pct else None,
        })

    return result


@router.get("/margins/{site_id}")
def get_margins(
    site_id: str,
    start: date | None = Query(None),
    end: date | None = Query(None),
    db: Session = Depends(get_db),
):
    """Daily margins for one site, optionally filtered by date range."""
    query = db.query(DailyMargin).filter(DailyMargin.site_id == site_id)

    if start:
        query = query.filter(DailyMargin.work_date >= start)
    if end:
        query = query.filter(DailyMargin.work_date <= end)

    rows = query.order_by(DailyMargin.work_date).all()

    return [
        {
            "work_date": str(r.work_date),
            "total_cost": float(r.total_cost),
            "total_revenue": float(r.total_revenue),
            "margin_amount": float(r.margin_amount),
            "margin_pct": float(r.margin_pct) if r.margin_pct else None,
            "worker_count": r.worker_count,
            "total_hours": float(r.total_hours),
        }
        for r in rows
    ]


@router.get("/quality")
def get_quality(db: Session = Depends(get_db)):
    """Quarantine records for data quality view."""
    total = db.query(QuarantineRecord).count()
    records = (
        db.query(QuarantineRecord)
        .order_by(desc(QuarantineRecord.quarantined_at))
        .limit(500)
        .all()
    )

    # Total records processed (sum of all main tables)
    total_processed = db.query(Timesheet).count()

    return {
        "total_quarantined": total,
        "total_processed": total_processed,
        "records": [
            {
                "source_table": r.source_table,
                "check_name": r.check_name,
                "failure_reason": r.failure_reason,
                "raw_data": r.raw_data,
                "quarantined_at": str(r.quarantined_at) if r.quarantined_at else None,
            }
            for r in records
        ],
    }


@router.post("/ingest")
def trigger_ingest(db: Session = Depends(get_db)):
    """Trigger the ETL pipeline."""
    from app.etl.pipeline import run_pipeline

    data_dir = Path("data/synthetic")
    result = run_pipeline(data_dir, db)

    return {
        "status": "complete",
        "total_loaded": result.total_loaded,
        "total_quarantined": result.total_quarantined,
        "errors": result.errors,
    }


@router.post("/calculate")
def trigger_calculate(db: Session = Depends(get_db)):
    """Trigger margin recalculation for all sites."""
    from app.engine.calculator import calculate_all_margins

    result = calculate_all_margins(db, date(2025, 9, 1), date(2026, 4, 30))

    return {
        "status": "complete",
        "total_rows": result["total_rows"],
        "sites_processed": result["sites_processed"],
        "warnings_count": len(result["warnings"]),
    }
