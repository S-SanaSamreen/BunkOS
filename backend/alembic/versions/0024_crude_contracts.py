"""0024 - Sprint 6 Crude Contracts (GAP-15 / S6-T1)

Creates crude_contracts table for long-term crude supply agreements.
"""
from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from alembic import op

revision = "0024_crude_contracts"
down_revision = "0023_notifications"

def upgrade() -> None:
    op.create_table(
        "crude_contracts",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", pg.UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("contract_number", sa.String(50), nullable=False),
        sa.Column("counterparty_name", sa.String(255), nullable=False),
        sa.Column("counterparty_type", sa.String(50), nullable=False),  # e.g., "PRODUCER", "TRADER", "MIDDLEMAN"
        sa.Column("product_type", sa.String(50), nullable=False),  # e.g., "LIGHT_CRUDE", "HEAVY_CRUDE", "NGL"
        sa.Column("delivery_term", sa.String(50), nullable=False),  # e.g., "FOB", "CIF", "EX_WORKS"
        sa.Column("volume_commitment_kl", sa.Numeric(15, 4), nullable=False),
        sa.Column("contract_start_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("contract_end_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("price_per_kl", sa.Numeric(15, 4), nullable=True),
        sa.Column("currency", sa.String(3), nullable=False, server_default="USD"),
        sa.Column("status", sa.String(50), nullable=False, server_default="ACTIVE"),  # ACTIVE/EXPIRED/TERMINATED
        sa.Column("signed_by", pg.UUID(as_uuid=True), nullable=True),
        sa.Column("signed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )

def downgrade() -> None:
    op.drop_table("crude_contracts")