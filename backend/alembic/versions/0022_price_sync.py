"""0022 - Sprint 4 Price Sync (RET-16 / GAP-05)

Creates price change tracking table for enterprise → station price propagation.
"""
from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from alembic import op

revision = "0022_price_sync"
down_revision = "0021_wet_stock"

def upgrade() -> None:
    op.create_table(
        "price_change_notifications",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", pg.UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("product_id", pg.UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("new_price", sa.Numeric(18, 4), nullable=False),
        sa.Column("old_price", sa.Numeric(18, 4), nullable=True),
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
        sa.Column("changed_by", pg.UUID(as_uuid=True), nullable=True),
        sa.Column("changed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("status", sa.String(50), nullable=False, server_default="PENDING"),  # PENDING/SENT/APPLIED
        sa.Column("station_node_id", pg.UUID(as_uuid=True), nullable=True, index=True),
        sa.Column("description", sa.Text(), nullable=True),
    )

def downgrade() -> None:
    op.drop_table("price_change_notifications")