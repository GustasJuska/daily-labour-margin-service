"""
Per-table configuration for the ETL pipeline.

Each TableConfig defines validation rules: required fields, allowed ranges,
FK references, uniqueness keys, and temporal overlap grouping.
"""

from dataclasses import dataclass, field
from app.models.tables import (
    Site, Worker, PayRate, ChargeRate, OvertimeRule,
    Allowance, Timesheet,
)


@dataclass
class FKCheck:
    column: str
    reference_table: str
    reference_column: str


@dataclass
class TableConfig:
    csv_filename: str
    target_table: str
    model_class: type
    drop_columns: list[str] = field(default_factory=list)
    required_columns: list[str] = field(default_factory=list)
    date_columns: list[str] = field(default_factory=list)
    uniqueness_key: list[str] | None = None
    range_checks: dict[str, tuple[float, float]] = field(default_factory=dict)
    temporal: bool = False
    temporal_group_cols: list[str] | None = None
    fk_checks: list[FKCheck] = field(default_factory=list)


SITES_CONFIG = TableConfig(
    csv_filename="sites.csv",
    target_table="sites",
    model_class=Site,
    drop_columns=[],
    required_columns=["site_id", "site_name", "client_name"],
    uniqueness_key=["site_id"],
)

WORKERS_CONFIG = TableConfig(
    csv_filename="workers.csv",
    target_table="workers",
    model_class=Worker,
    drop_columns=[],
    required_columns=["worker_id", "first_name", "last_name", "role"],
    uniqueness_key=["worker_id"],
)

PAY_RATES_CONFIG = TableConfig(
    csv_filename="pay_rates.csv",
    target_table="pay_rates",
    model_class=PayRate,
    drop_columns=["rate_id"],
    required_columns=["worker_id", "role", "site_id", "hourly_rate", "valid_from"],
    date_columns=["valid_from", "valid_to"],
    range_checks={"hourly_rate": (5.0, 100.0)},
    temporal=True,
    temporal_group_cols=["worker_id", "site_id", "role"],
    fk_checks=[
        FKCheck("worker_id", "workers", "worker_id"),
        FKCheck("site_id", "sites", "site_id"),
    ],
)

CHARGE_RATES_CONFIG = TableConfig(
    csv_filename="charge_rates.csv",
    target_table="charge_rates",
    model_class=ChargeRate,
    drop_columns=["rate_id"],
    required_columns=["client_name", "role", "site_id", "hourly_rate", "valid_from"],
    date_columns=["valid_from", "valid_to"],
    range_checks={"hourly_rate": (5.0, 100.0)},
    temporal=True,
    temporal_group_cols=["site_id", "role"],
    fk_checks=[
        FKCheck("site_id", "sites", "site_id"),
    ],
)

OVERTIME_RULES_CONFIG = TableConfig(
    csv_filename="overtime_rules.csv",
    target_table="overtime_rules",
    model_class=OvertimeRule,
    drop_columns=["rule_id"],
    required_columns=["site_id", "day_type", "multiplier", "valid_from"],
    # role is nullable here: applies to all roles when NULL
    date_columns=["valid_from", "valid_to"],
    range_checks={"multiplier": (0.5, 5.0)},
    temporal=True,
    temporal_group_cols=["site_id", "day_type"],
    fk_checks=[
        FKCheck("site_id", "sites", "site_id"),
    ],
)

ALLOWANCES_CONFIG = TableConfig(
    csv_filename="allowances.csv",
    target_table="allowances",
    model_class=Allowance,
    drop_columns=["allowance_id"],
    required_columns=["site_id", "allowance_type", "daily_amount", "valid_from"],
    # role is nullable here too
    date_columns=["valid_from", "valid_to"],
    range_checks={"daily_amount": (0.0, 500.0)},
    temporal=True,
    temporal_group_cols=["site_id", "allowance_type"],
    fk_checks=[
        FKCheck("site_id", "sites", "site_id"),
    ],
)

TIMESHEETS_CONFIG = TableConfig(
    csv_filename="timesheets.csv",
    target_table="timesheets",
    model_class=Timesheet,
    drop_columns=["timesheet_id"],
    required_columns=["worker_id", "site_id", "work_date", "hours_worked", "shift_type"],
    date_columns=["work_date"],
    uniqueness_key=["worker_id", "site_id", "work_date", "shift_type"],
    range_checks={"hours_worked": (0.01, 16.0)},
    fk_checks=[
        FKCheck("worker_id", "workers", "worker_id"),
        FKCheck("site_id", "sites", "site_id"),
    ],
)

# Sites and workers load first because other tables have FKs pointing to them
TABLE_CONFIGS: dict[str, TableConfig] = {
    "sites": SITES_CONFIG,
    "workers": WORKERS_CONFIG,
    "pay_rates": PAY_RATES_CONFIG,
    "charge_rates": CHARGE_RATES_CONFIG,
    "overtime_rules": OVERTIME_RULES_CONFIG,
    "allowances": ALLOWANCES_CONFIG,
    "timesheets": TIMESHEETS_CONFIG,
}

LOAD_ORDER: list[str] = [
    "sites",
    "workers",
    "pay_rates",
    "charge_rates",
    "overtime_rules",
    "allowances",
    "timesheets",
]
