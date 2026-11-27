"""0008 station assets: dispensers, nozzles, storage tanks, station prices

Revision ID: 0008_station_assets
Revises: 0007_audit_and_documents
Create Date: 2026-11-27
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision: str = "0008_station_assets"
down_revision: Union[str, None] = "0007_audit_and_documents"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    dispenser_status = sa.Enum("ACTIVE", "INACTIVE", "UNDER_MAINTENANCE", name="dispenserstatus", create_type=True)
    nozzle_status = sa.Enum("ACTIVE", "INACTIVE", "UNDER_MAINTENANCE", name="nozzlestatus", create_type=True)
    tank_status = sa.Enum("ACTIVE", "INACTIVE", "UNDER_MAINTENANCE", name="tankstatus", create_type=True)

    op.create_table(
        "dispensers",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("node_id", UUID(as_uuid=True), sa.ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("label", sa.String(100), nullable=False),
        sa.Column("status", dispenser_status, server_default="ACTIVE", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_dispensers_tenant_id", "dispensers", ["tenant_id"])
    op.create_index("ix_dispensers_node_id", "dispensers", ["node_id"])

    op.create_table(
        "nozzles",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("dispenser_id", UUID(as_uuid=True), sa.ForeignKey("dispensers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("product_id", UUID(as_uuid=True), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("label", sa.String(100), nullable=False),
        sa.Column("status", nozzle_status, server_default="ACTIVE", nullable=False),
        sa.Column("meter_rollover_limit", sa.Numeric(18, 4), server_default="99999.9999", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_nozzles_tenant_id", "nozzles", ["tenant_id"])
    op.create_index("ix_nozzles_dispenser_id", "nozzles", ["dispenser_id"])
    op.create_index("ix_nozzles_product_id", "nozzles", ["product_id"])

    op.create_table(
        "storage_tanks",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("node_id", UUID(as_uuid=True), sa.ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("product_id", UUID(as_uuid=True), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("label", sa.String(100), nullable=False),
        sa.Column("capacity_litres", sa.Numeric(18, 4), nullable=False),
        sa.Column("status", tank_status, server_default="ACTIVE", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_storage_tanks_tenant_id", "storage_tanks", ["tenant_id"])
    op.create_index("ix_storage_tanks_node_id", "storage_tanks", ["node_id"])

    op.create_table(
        "station_prices",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("node_id", UUID(as_uuid=True), sa.ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("product_id", UUID(as_uuid=True), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
        sa.Column("grade_id", UUID(as_uuid=True), sa.ForeignKey("product_grades.id", ondelete="SET NULL"), nullable=True),
        sa.Column("selling_price", sa.Numeric(18, 4), nullable=False),
        sa.Column("currency", sa.String(3), server_default="INR", nullable=False),
        sa.Column("effective_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("effective_to", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", UUID(as_uuid=True), nullable=True),
        sa.Column("approved_by", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_station_prices_tenant_id", "station_prices", ["tenant_id"])
    op.create_index("ix_station_prices_node_id", "station_prices", ["node_id"])

    for table in ("dispensers", "nozzles", "storage_tanks", "station_prices"):
        op.execute(f"GRANT SELECT, INSERT, UPDATE ON TABLE {table} TO bunkos_app;")
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY;")
        op.execute(f"""
            CREATE POLICY {table}_isolation ON {table} FOR ALL TO bunkos_app
                USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
                WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);
            CREATE POLICY {table}_migrator ON {table} FOR ALL TO bunkos_migrator USING (true) WITH CHECK (true);
        """)


def downgrade() -> None:
    for table in ("station_prices", "storage_tanks", "nozzles", "dispensers"):
        op.drop_table(table)
    op.execute("DROP TYPE IF EXISTS tankstatus;")
    op.execute("DROP TYPE IF EXISTS nozzlestatus;")
    op.execute("DROP TYPE IF EXISTS dispenserstatus;")
