"""0016 - Supply & Logistics tables (Phase 4).

Creates:
  - terminal_loadings
  - tanker_trip_orders
  - custody_transfer_records
  - transit_loss_records
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0016_supply_logistics"
down_revision = "0015_commercial_operations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ------------------------------------------------------------------ #
    #  terminal_loadings
    # ------------------------------------------------------------------ #
    op.create_table(
        "terminal_loadings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("loading_number", sa.String(50), nullable=False),
        sa.Column("terminal_node_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("loaded_qty_kl", sa.Numeric(12, 4), nullable=False),
        sa.Column("density_at_loading", sa.Numeric(8, 6), nullable=True),
        sa.Column("vehicle_number", sa.String(30), nullable=False),
        sa.Column("driver_name", sa.String(100), nullable=False),
        sa.Column("driver_license", sa.String(50), nullable=True),
        sa.Column("loading_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="PENDING"),
        sa.Column("seal_number", sa.String(50), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.UniqueConstraint("loading_number", "tenant_id", name="uq_loading_number_tenant"),
    )
    op.create_index("ix_terminal_loadings_tenant_id", "terminal_loadings", ["tenant_id"])
    op.execute("ALTER TABLE terminal_loadings FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation ON terminal_loadings
        USING (tenant_id = current_setting('app.tenant_id', TRUE)::uuid)
        WITH CHECK (tenant_id = current_setting('app.tenant_id', TRUE)::uuid)
    """)
    op.execute("GRANT ALL ON terminal_loadings TO bunkos_app")

    # ------------------------------------------------------------------ #
    #  tanker_trip_orders
    # ------------------------------------------------------------------ #
    op.create_table(
        "tanker_trip_orders",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("trip_number", sa.String(50), nullable=False),
        sa.Column("loading_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("terminal_loadings.id"), nullable=False),
        sa.Column("destination_node_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("planned_qty_kl", sa.Numeric(12, 4), nullable=False),
        sa.Column("dispatched_qty_kl", sa.Numeric(12, 4), nullable=True),
        sa.Column("origin_location", sa.String(200), nullable=True),
        sa.Column("destination_location", sa.String(200), nullable=True),
        sa.Column("estimated_arrival", sa.DateTime(timezone=True), nullable=True),
        sa.Column("actual_departure", sa.DateTime(timezone=True), nullable=True),
        sa.Column("actual_arrival", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="PLANNED"),
        sa.Column("dispatcher_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("dispatch_notes", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.UniqueConstraint("trip_number", "tenant_id", name="uq_trip_number_tenant"),
    )
    op.create_index("ix_tanker_trip_orders_tenant_id", "tanker_trip_orders", ["tenant_id"])
    op.execute("ALTER TABLE tanker_trip_orders FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation ON tanker_trip_orders
        USING (tenant_id = current_setting('app.tenant_id', TRUE)::uuid)
        WITH CHECK (tenant_id = current_setting('app.tenant_id', TRUE)::uuid)
    """)
    op.execute("GRANT ALL ON tanker_trip_orders TO bunkos_app")

    # ------------------------------------------------------------------ #
    #  custody_transfer_records
    # ------------------------------------------------------------------ #
    op.create_table(
        "custody_transfer_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("transfer_number", sa.String(50), nullable=False),
        sa.Column("trip_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tanker_trip_orders.id"), nullable=False),
        sa.Column("receiving_node_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("received_qty_kl", sa.Numeric(12, 4), nullable=False),
        sa.Column("density_at_receipt", sa.Numeric(8, 6), nullable=True),
        sa.Column("temperature_celsius", sa.Numeric(6, 2), nullable=True),
        sa.Column("outcome", sa.String(20), nullable=False, server_default="ACCEPTED"),
        sa.Column("rejection_reason", sa.Text, nullable=True),
        sa.Column("received_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("transfer_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("seal_intact", sa.Boolean, nullable=False, server_default="TRUE"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.UniqueConstraint("transfer_number", "tenant_id", name="uq_transfer_number_tenant"),
    )
    op.create_index("ix_custody_transfer_records_tenant_id", "custody_transfer_records", ["tenant_id"])
    op.execute("ALTER TABLE custody_transfer_records FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation ON custody_transfer_records
        USING (tenant_id = current_setting('app.tenant_id', TRUE)::uuid)
        WITH CHECK (tenant_id = current_setting('app.tenant_id', TRUE)::uuid)
    """)
    op.execute("GRANT ALL ON custody_transfer_records TO bunkos_app")

    # ------------------------------------------------------------------ #
    #  transit_loss_records
    # ------------------------------------------------------------------ #
    op.create_table(
        "transit_loss_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("custody_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("custody_transfer_records.id"), nullable=False, unique=True),
        sa.Column("loaded_qty_kl", sa.Numeric(12, 4), nullable=False),
        sa.Column("received_qty_kl", sa.Numeric(12, 4), nullable=False),
        sa.Column("loss_qty_kl", sa.Numeric(12, 4), nullable=False),
        sa.Column("loss_pct", sa.Numeric(6, 4), nullable=False),
        sa.Column("allowable_loss_pct", sa.Numeric(6, 4), nullable=False, server_default="0.5000"),
        sa.Column("is_excess", sa.Boolean, nullable=False, server_default="FALSE"),
        sa.Column("investigation_notes", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.CheckConstraint("loss_pct >= 0 AND loss_pct <= 100", name="ck_loss_pct_range"),
        sa.UniqueConstraint("custody_id", name="uq_transit_loss_custody"),
    )
    op.create_index("ix_transit_loss_records_tenant_id", "transit_loss_records", ["tenant_id"])
    op.execute("ALTER TABLE transit_loss_records FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation ON transit_loss_records
        USING (tenant_id = current_setting('app.tenant_id', TRUE)::uuid)
        WITH CHECK (tenant_id = current_setting('app.tenant_id', TRUE)::uuid)
    """)
    op.execute("GRANT ALL ON transit_loss_records TO bunkos_app")


def downgrade() -> None:
    op.drop_table("transit_loss_records")
    op.drop_table("custody_transfer_records")
    op.drop_table("tanker_trip_orders")
    op.drop_table("terminal_loadings")
