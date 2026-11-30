"""0019 - Sprint 2 Terminal Management (TRM).

Creates:
  terminal_tanks        — TRM-01 tank farm master
  terminal_receipts     — TRM-02 pipeline/ship/road receipts
  gantry_loading_orders — TRM-03 bay scheduling + loading auth
  weighbridge_records   — TRM-04 gross/tare/net weights
  terminal_stock_ledger — TRM-05 per-tank stock ledger entries
  permits_to_work       — TRM-09 safety permits
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from alembic import op

revision = "0019_terminal_management"
down_revision = "0018_security_hardening"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "terminal_tanks",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", pg.UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("node_id", pg.UUID(as_uuid=True), sa.ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("product_id", pg.UUID(as_uuid=True), sa.ForeignKey("products.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("tank_code", sa.String(50), nullable=False),
        sa.Column("label", sa.String(100), nullable=False),
        sa.Column("capacity_kl", sa.Numeric(14, 4), nullable=False),
        sa.Column("dead_stock_kl", sa.Numeric(14, 4), nullable=False, server_default="0"),
        sa.Column("safe_fill_kl", sa.Numeric(14, 4), nullable=True),
        sa.Column("current_stock_kl", sa.Numeric(14, 4), nullable=False, server_default="0"),
        sa.Column("last_dip_kl", sa.Numeric(14, 4), nullable=True),
        sa.Column("last_dip_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("tank_code", "tenant_id", name="uq_tank_code_tenant"),
    )

    op.create_table(
        "terminal_receipts",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", pg.UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("tank_id", pg.UUID(as_uuid=True), sa.ForeignKey("terminal_tanks.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("receipt_number", sa.String(50), nullable=False),
        sa.Column("receipt_mode", sa.String(20), nullable=False),   # PIPELINE / SHIP / RAIL / ROAD
        sa.Column("quantity_kl", sa.Numeric(14, 4), nullable=False),
        sa.Column("density_kg_l", sa.Numeric(8, 6), nullable=True),
        sa.Column("temperature_c", sa.Numeric(6, 2), nullable=True),
        sa.Column("quality_passed", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("quality_notes", sa.Text(), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("received_by", pg.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("receipt_number", "tenant_id", name="uq_receipt_number_tenant"),
    )

    op.create_table(
        "gantry_loading_orders",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", pg.UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("tank_id", pg.UUID(as_uuid=True), sa.ForeignKey("terminal_tanks.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("order_number", sa.String(50), nullable=False),
        sa.Column("vehicle_number", sa.String(30), nullable=False),
        sa.Column("driver_name", sa.String(100), nullable=False),
        sa.Column("driver_license", sa.String(50), nullable=True),
        sa.Column("seal_numbers", sa.Text(), nullable=True),          # comma-separated per compartment
        sa.Column("authorised_qty_kl", sa.Numeric(14, 4), nullable=False),
        sa.Column("loaded_qty_kl", sa.Numeric(14, 4), nullable=True),
        sa.Column("density_kg_l", sa.Numeric(8, 6), nullable=True),
        sa.Column("temperature_c", sa.Numeric(6, 2), nullable=True),
        sa.Column("pre_checks_passed", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("status", sa.String(20), nullable=False, server_default="PENDING"),  # PENDING/AUTHORISED/LOADED/CANCELLED
        sa.Column("authorised_by", pg.UUID(as_uuid=True), nullable=True),
        sa.Column("authorised_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("loaded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("order_number", "tenant_id", name="uq_gantry_order_tenant"),
    )

    op.create_table(
        "weighbridge_records",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", pg.UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("loading_order_id", pg.UUID(as_uuid=True), sa.ForeignKey("gantry_loading_orders.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("gross_weight_kg", sa.Numeric(14, 2), nullable=False),
        sa.Column("tare_weight_kg", sa.Numeric(14, 2), nullable=False),
        sa.Column("net_weight_kg", sa.Numeric(14, 2), nullable=False),
        sa.Column("density_kg_l", sa.Numeric(8, 6), nullable=True),
        sa.Column("volume_kl", sa.Numeric(14, 4), nullable=True),    # derived: net_weight / density / 1000
        sa.Column("weighed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("weighed_by", pg.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "terminal_stock_ledger",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", pg.UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("tank_id", pg.UUID(as_uuid=True), sa.ForeignKey("terminal_tanks.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("entry_type", sa.String(20), nullable=False),       # RECEIPT / DISPATCH / ADJUSTMENT / DIP
        sa.Column("reference_id", pg.UUID(as_uuid=True), nullable=True),  # FK to receipt/loading order
        sa.Column("quantity_kl", sa.Numeric(14, 4), nullable=False),  # positive=in, negative=out
        sa.Column("balance_kl", sa.Numeric(14, 4), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("entry_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", pg.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "permits_to_work",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", pg.UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("node_id", pg.UUID(as_uuid=True), sa.ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("permit_number", sa.String(50), nullable=False),
        sa.Column("work_description", sa.Text(), nullable=False),
        sa.Column("permit_type", sa.String(50), nullable=False),      # HOT_WORK / CONFINED_SPACE / ELECTRICAL / GENERAL
        sa.Column("status", sa.String(20), nullable=False, server_default="OPEN"),  # OPEN/ACTIVE/CLOSED/CANCELLED
        sa.Column("valid_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=False),
        sa.Column("issued_by", pg.UUID(as_uuid=True), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("permit_number", "tenant_id", name="uq_permit_number_tenant"),
    )


def downgrade() -> None:
    op.drop_table("permits_to_work")
    op.drop_table("terminal_stock_ledger")
    op.drop_table("weighbridge_records")
    op.drop_table("gantry_loading_orders")
    op.drop_table("terminal_receipts")
    op.drop_table("terminal_tanks")
