"""server-side defaults and nullable margin_pct

Revision ID: 81cdf7f978f2
Revises: 8980301233ab
Create Date: 2026-04-02 06:42:48.544355

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '81cdf7f978f2'
down_revision: Union[str, Sequence[str], None] = '8980301233ab'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # margin_pct should be nullable (division by zero when revenue is 0)
    op.alter_column('daily_margins', 'margin_pct',
               existing_type=sa.NUMERIC(precision=6, scale=2),
               nullable=True)

    # Add server-side defaults so inserts work outside SQLAlchemy too
    # -- timestamp columns --
    op.alter_column('sites', 'created_at', server_default=sa.func.now())
    op.alter_column('workers', 'created_at', server_default=sa.func.now())
    op.alter_column('pay_rates', 'created_at', server_default=sa.func.now())
    op.alter_column('charge_rates', 'created_at', server_default=sa.func.now())
    op.alter_column('overtime_rules', 'created_at', server_default=sa.func.now())
    op.alter_column('allowances', 'created_at', server_default=sa.func.now())
    op.alter_column('timesheets', 'submitted_at', server_default=sa.func.now())
    op.alter_column('quarantine', 'quarantined_at', server_default=sa.func.now())
    op.alter_column('daily_margins', 'calculated_at', server_default=sa.func.now())

    # -- boolean defaults --
    op.alter_column('sites', 'is_active', server_default=sa.text("true"))
    op.alter_column('workers', 'is_active', server_default=sa.text("true"))

    # -- currency defaults --
    op.alter_column('pay_rates', 'currency', server_default="GBP")
    op.alter_column('charge_rates', 'currency', server_default="GBP")
    op.alter_column('allowances', 'currency', server_default="GBP")

    # -- shift_type default --
    op.alter_column('timesheets', 'shift_type', server_default="weekday")


def downgrade() -> None:
    """Downgrade schema."""
    op.alter_column('daily_margins', 'margin_pct',
               existing_type=sa.NUMERIC(precision=6, scale=2),
               nullable=False)

    # Remove server-side defaults
    op.alter_column('sites', 'created_at', server_default=None)
    op.alter_column('workers', 'created_at', server_default=None)
    op.alter_column('pay_rates', 'created_at', server_default=None)
    op.alter_column('charge_rates', 'created_at', server_default=None)
    op.alter_column('overtime_rules', 'created_at', server_default=None)
    op.alter_column('allowances', 'created_at', server_default=None)
    op.alter_column('timesheets', 'submitted_at', server_default=None)
    op.alter_column('quarantine', 'quarantined_at', server_default=None)
    op.alter_column('daily_margins', 'calculated_at', server_default=None)
    op.alter_column('sites', 'is_active', server_default=None)
    op.alter_column('workers', 'is_active', server_default=None)
    op.alter_column('pay_rates', 'currency', server_default=None)
    op.alter_column('charge_rates', 'currency', server_default=None)
    op.alter_column('allowances', 'currency', server_default=None)
    op.alter_column('timesheets', 'shift_type', server_default=None)
