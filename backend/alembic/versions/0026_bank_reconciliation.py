"""0026 - Sprint 7 Bank Reconciliation (FIN-07 / GAP-21)

Creates bank_statement_lines table for bank reconciliation.
"""
from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from alembic import op

revision = "0026_bank_reconciliation"
down_revision = "0025_crude_tankage"

def upgrade() -> None:
    op.create_table(
        "bank_statement_lines",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", pg.UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("statement_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("description", sa.String(255), nullable=False),
        sa.Column("reference_number", sa.String(100), nullable=True),
        sa.Column("debit_amount", sa.Numeric(18, 4), nullable=True),
        sa.Column("credit_amount", sa.Numeric(18, 4), nullable=True),
        sa.Column("balance_after", sa.Numeric(18, 4), nullable=True),
        sa.Column("currency", sa.String(3), nullable=False, server_default="USD"),
        sa.Column("matched", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("matched_to_shift_id", pg.UUID(as_uuid=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )

def downgrade() -> None:
    op.drop_table("bank_statement_lines")