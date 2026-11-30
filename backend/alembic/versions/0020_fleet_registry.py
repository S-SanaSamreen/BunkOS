"""0020 - Sprint 3 Fleet Registry & Logistics Completion (LOG).

Creates:
  transporters          — S3-T1 transporter companies
  tank_trucks           — S3-T1 vehicle registry
  drivers               — S3-T1 driver registry
  proof_of_deliveries   — S3-T4 POD required before trip close
  freight_rates         — S3-T5 per-transporter rate cards
  freight_invoices      — S3-T5 transporter invoices

Alters:
  tanker_trip_orders    — adds truck_id, driver_id (S3-T2)
  fuel_receipts         — adds indent_id, loading_id (S3-T6)
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from alembic import op

revision = "0020_fleet_registry"
down_revision = "0019_terminal_management"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "transporters",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", pg.UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("contact_name", sa.String(100), nullable=True),
        sa.Column("contact_phone", sa.String(30), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("code", "tenant_id", name="uq_transporter_code_tenant"),
    )

    op.create_table(
        "tank_trucks",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", pg.UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("transporter_id", pg.UUID(as_uuid=True), sa.ForeignKey("transporters.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("registration_number", sa.String(30), nullable=False),
        sa.Column("capacity_kl", sa.Numeric(10, 4), nullable=False),
        sa.Column("compartments", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("registration_number", "tenant_id", name="uq_truck_reg_tenant"),
    )

    op.create_table(
        "drivers",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", pg.UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("transporter_id", pg.UUID(as_uuid=True), sa.ForeignKey("transporters.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("full_name", sa.String(100), nullable=False),
        sa.Column("license_number", sa.String(50), nullable=False),
        sa.Column("license_expiry", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("license_number", "tenant_id", name="uq_driver_license_tenant"),
    )

    # Extend tanker_trip_orders with fleet FK columns
    op.add_column("tanker_trip_orders", sa.Column("truck_id", pg.UUID(as_uuid=True), sa.ForeignKey("tank_trucks.id", ondelete="SET NULL"), nullable=True))
    op.add_column("tanker_trip_orders", sa.Column("driver_id", pg.UUID(as_uuid=True), sa.ForeignKey("drivers.id", ondelete="SET NULL"), nullable=True))

    op.create_table(
        "proof_of_deliveries",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", pg.UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("trip_id", pg.UUID(as_uuid=True), sa.ForeignKey("tanker_trip_orders.id", ondelete="RESTRICT"), nullable=False, unique=True),
        sa.Column("dip_reading_kl", sa.Numeric(14, 4), nullable=False),
        sa.Column("acknowledged_by", pg.UUID(as_uuid=True), nullable=False),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("seal_verified", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("seal_mismatch_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "freight_rates",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", pg.UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("transporter_id", pg.UUID(as_uuid=True), sa.ForeignKey("transporters.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("origin_node_id", pg.UUID(as_uuid=True), nullable=True),
        sa.Column("destination_node_id", pg.UUID(as_uuid=True), nullable=True),
        sa.Column("rate_per_kl", sa.Numeric(12, 4), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
        sa.Column("effective_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("effective_to", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "freight_invoices",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", pg.UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("transporter_id", pg.UUID(as_uuid=True), sa.ForeignKey("transporters.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("invoice_number", sa.String(50), nullable=False),
        sa.Column("period_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_to", sa.DateTime(timezone=True), nullable=False),
        sa.Column("total_kl", sa.Numeric(14, 4), nullable=False),
        sa.Column("amount", sa.Numeric(14, 4), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
        sa.Column("status", sa.String(20), nullable=False, server_default="PENDING"),  # PENDING/APPROVED/PAID
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("invoice_number", "tenant_id", name="uq_freight_invoice_tenant"),
    )

    # S3-T6: link fuel_receipts back to indent and loading order
    op.add_column("fuel_receipts", sa.Column("indent_id", pg.UUID(as_uuid=True), nullable=True))
    op.add_column("fuel_receipts", sa.Column("loading_id", pg.UUID(as_uuid=True), nullable=True))


def downgrade() -> None:
    op.drop_column("fuel_receipts", "loading_id")
    op.drop_column("fuel_receipts", "indent_id")
    op.drop_table("freight_invoices")
    op.drop_table("freight_rates")
    op.drop_table("proof_of_deliveries")
    op.drop_column("tanker_trip_orders", "driver_id")
    op.drop_column("tanker_trip_orders", "truck_id")
    op.drop_table("drivers")
    op.drop_table("tank_trucks")
    op.drop_table("transporters")
