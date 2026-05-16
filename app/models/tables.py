"""
Database models for the margin service.

Temporal modelling: rate tables use valid_from/valid_to columns so the system
never overwrites history. A January day always calculates with January rates
even after rates change in March.
"""

from datetime import date, datetime
from decimal import Decimal
from sqlalchemy import (
    String, Numeric, Date, DateTime, Text, Boolean, Integer,
    ForeignKey, CheckConstraint, UniqueConstraint, Index, JSON,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class Site(Base):
    __tablename__ = "sites"

    site_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    site_name: Mapped[str] = mapped_column(String(200), nullable=False)
    client_name: Mapped[str] = mapped_column(String(200), nullable=False)
    location: Mapped[str | None] = mapped_column(String(300))
    is_active: Mapped[bool] = mapped_column(Boolean, server_default="true")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )

    timesheets: Mapped[list["Timesheet"]] = relationship(back_populates="site")
    pay_rates: Mapped[list["PayRate"]] = relationship(back_populates="site")
    charge_rates: Mapped[list["ChargeRate"]] = relationship(back_populates="site")
    overtime_rules: Mapped[list["OvertimeRule"]] = relationship(back_populates="site")
    allowances: Mapped[list["Allowance"]] = relationship(back_populates="site")


class Worker(Base):
    __tablename__ = "workers"

    worker_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    role: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str | None] = mapped_column(String(200))
    is_active: Mapped[bool] = mapped_column(Boolean, server_default="true")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )

    timesheets: Mapped[list["Timesheet"]] = relationship(back_populates="worker")
    pay_rates: Mapped[list["PayRate"]] = relationship(back_populates="worker")


class PayRate(Base):
    """What the company pays a worker per hour. Temporal: multiple rows per
    worker, each covering a date range (valid_from to valid_to).
    valid_to = NULL means the rate is still current."""
    __tablename__ = "pay_rates"

    rate_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    worker_id: Mapped[str] = mapped_column(
        String(20), ForeignKey("workers.worker_id"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(100), nullable=False)
    site_id: Mapped[str] = mapped_column(
        String(20), ForeignKey("sites.site_id"), nullable=False
    )
    hourly_rate: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), server_default="GBP")
    valid_from: Mapped[date] = mapped_column(Date, nullable=False)
    valid_to: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint("valid_to IS NULL OR valid_to >= valid_from", name="ck_pay_rates_date_range"),
        CheckConstraint("hourly_rate > 0", name="ck_pay_rates_positive_rate"),
        Index("ix_pay_rates_lookup", "worker_id", "site_id", "role", "valid_from"),
    )

    worker: Mapped["Worker"] = relationship(back_populates="pay_rates")
    site: Mapped["Site"] = relationship(back_populates="pay_rates")


class ChargeRate(Base):
    """What the client is charged per hour for a role on a site.
    Same temporal pattern as PayRate. Margin = charge rate - pay rate."""
    __tablename__ = "charge_rates"

    rate_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    client_name: Mapped[str] = mapped_column(String(200), nullable=False)
    role: Mapped[str] = mapped_column(String(100), nullable=False)
    site_id: Mapped[str] = mapped_column(
        String(20), ForeignKey("sites.site_id"), nullable=False
    )
    hourly_rate: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), server_default="GBP")
    valid_from: Mapped[date] = mapped_column(Date, nullable=False)
    valid_to: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint("valid_to IS NULL OR valid_to >= valid_from", name="ck_charge_rates_date_range"),
        CheckConstraint("hourly_rate > 0", name="ck_charge_rates_positive_rate"),
        Index("ix_charge_rates_lookup", "site_id", "role", "valid_from"),
    )

    site: Mapped["Site"] = relationship(back_populates="charge_rates")


class OvertimeRule(Base):
    """Multiplier for different shift types, e.g. Saturday = 1.5x.
    Temporal: rules can change over time. Role is nullable (applies to all)."""
    __tablename__ = "overtime_rules"

    rule_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    site_id: Mapped[str] = mapped_column(
        String(20), ForeignKey("sites.site_id"), nullable=False
    )
    role: Mapped[str | None] = mapped_column(String(100))
    day_type: Mapped[str] = mapped_column(String(20), nullable=False)  # weekday, saturday, sunday, night
    multiplier: Mapped[Decimal] = mapped_column(Numeric(4, 2), nullable=False)
    valid_from: Mapped[date] = mapped_column(Date, nullable=False)
    valid_to: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint("valid_to IS NULL OR valid_to >= valid_from", name="ck_overtime_rules_date_range"),
        CheckConstraint("multiplier > 0", name="ck_overtime_rules_positive_mult"),
        Index("ix_overtime_rules_lookup", "site_id", "day_type", "valid_from"),
    )

    site: Mapped["Site"] = relationship(back_populates="overtime_rules")


class Allowance(Base):
    """Daily flat-rate payments like travel, lodge, bonus. Temporal."""
    __tablename__ = "allowances"

    allowance_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    site_id: Mapped[str] = mapped_column(
        String(20), ForeignKey("sites.site_id"), nullable=False
    )
    role: Mapped[str | None] = mapped_column(String(100))
    allowance_type: Mapped[str] = mapped_column(String(50), nullable=False)  # travel, lodge, bonus
    daily_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), server_default="GBP")
    valid_from: Mapped[date] = mapped_column(Date, nullable=False)
    valid_to: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint("valid_to IS NULL OR valid_to >= valid_from", name="ck_allowances_date_range"),
        CheckConstraint("daily_amount >= 0", name="ck_allowances_non_negative"),
        Index("ix_allowances_lookup", "site_id", "allowance_type", "valid_from"),
    )

    site: Mapped["Site"] = relationship(back_populates="allowances")


class Timesheet(Base):
    """One row per worker per site per day. The raw input for margin calculations."""
    __tablename__ = "timesheets"

    timesheet_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    worker_id: Mapped[str] = mapped_column(
        String(20), ForeignKey("workers.worker_id"), nullable=False
    )
    site_id: Mapped[str] = mapped_column(
        String(20), ForeignKey("sites.site_id"), nullable=False
    )
    work_date: Mapped[date] = mapped_column(Date, nullable=False)
    hours_worked: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    shift_type: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="weekday"
    )  # weekday, saturday, sunday, night
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint("hours_worked > 0 AND hours_worked <= 24", name="ck_timesheets_valid_hours"),
        UniqueConstraint("worker_id", "site_id", "work_date", "shift_type", name="uq_timesheets_one_entry_per_shift"),
        Index("ix_timesheets_site_date", "site_id", "work_date"),
        Index("ix_timesheets_worker_date", "worker_id", "work_date"),
    )

    worker: Mapped["Worker"] = relationship(back_populates="timesheets")
    site: Mapped["Site"] = relationship(back_populates="timesheets")


class QuarantineRecord(Base):
    """Rows that failed ETL quality checks end up here with the failure reason."""
    __tablename__ = "quarantine"

    quarantine_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_table: Mapped[str] = mapped_column(String(50), nullable=False)
    raw_data: Mapped[dict] = mapped_column(JSON, nullable=False)
    failure_reason: Mapped[str] = mapped_column(Text, nullable=False)
    check_name: Mapped[str | None] = mapped_column(String(100))
    quarantined_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )

    __table_args__ = (
        Index("ix_quarantine_source", "source_table", "quarantined_at"),
    )


class DailyMargin(Base):
    """Calculated daily margin per site. Cached output of the margin calculator."""
    __tablename__ = "daily_margins"

    margin_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    site_id: Mapped[str] = mapped_column(
        String(20), ForeignKey("sites.site_id"), nullable=False
    )
    work_date: Mapped[date] = mapped_column(Date, nullable=False)
    total_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    total_revenue: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    margin_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    margin_pct: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    worker_count: Mapped[int] = mapped_column(Integer, nullable=False)
    total_hours: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    warnings: Mapped[str | None] = mapped_column(Text)
    calculated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )

    __table_args__ = (
        UniqueConstraint("site_id", "work_date", name="uq_daily_margins_one_per_site_day"),
        Index("ix_daily_margins_lookup", "site_id", "work_date"),
    )
