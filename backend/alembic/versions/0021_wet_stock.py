"""0021 - Sprint 4 Wet Stock Reconciliation (RET-10 / GAP-04)

Creates wet_stock_reconciliations table for daily dip vs book reconciliation.
"""
from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from alembic import op

revision = "0021_wet_stock"
down_revision = "0020_fleet_registry"

def upgrade() -> None:
    op.create_table(
        "wet_stock_reconciliations",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", pg.UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("node_id", pg.UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("reconciliation_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("opening_balance_kl", sa.Numeric(12, 4), nullable=False),
        sa.Column("closing_balance_kl", sa.Numeric(12, 4), nullable=False),
        sa.Column("variance_kl", sa.Numeric(12, 4), nullable=False),
        sa.Column("adjusted_balance_kl", sa.Numeric(12, 4), nullable=False),
        sa.Column("noted_by", pg.UUID(as_uuid=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )

def downgrade() -> None:
    op.drop_table("wet_stock_reconciliations")