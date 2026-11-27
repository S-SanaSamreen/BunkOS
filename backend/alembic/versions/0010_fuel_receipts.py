"""0010 fuel receipts: fuel delivery receiving records

Revision ID: 0010_fuel_receipts
Revises: 0009_shifts_and_readings
Create Date: 2026-11-27
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision: str = "0010_fuel_receipts"
down_revision: Union[str, None] = "0009_shifts_and_readings"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    fuel_receipt_status = sa.Enum(
        "DRAFT", "VERIFIED", "FINALIZED", name="fuelreceiptstatus", create_type=True
    )

    op.create_table(
        "fuel_receipts",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("node_id", UUID(as_uuid=True), sa.ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("product_id", UUID(as_uuid=True), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "receiving_tank_id",
            UUID(as_uuid=True),
            sa.ForeignKey("storage_tanks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("receipt_number", sa.String(100), nullable=False),
        sa.Column("supplier_name", sa.String(255), nullable=False),
        sa.Column("tanker_number", sa.String(100), nullable=True),
        sa.Column("ordered_qty", sa.Numeric(18, 4), nullable=False),
        sa.Column("delivered_qty", sa.Numeric(18, 4), nullable=False),
        sa.Column("received_qty", sa.Numeric(18, 4), nullable=False),
        sa.Column("uom_code", sa.String(20), nullable=False),
        sa.Column("status", fuel_receipt_status, server_default="DRAFT", nullable=False),
        sa.Column("received_by", UUID(as_uuid=True), nullable=True),
        sa.Column("verified_by", UUID(as_uuid=True), nullable=True),
        sa.Column("receipt_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_fuel_receipts_tenant_id", "fuel_receipts", ["tenant_id"])
    op.create_index("ix_fuel_receipts_node_id", "fuel_receipts", ["node_id"])
    op.create_index("ix_fuel_receipts_receipt_number", "fuel_receipts", ["receipt_number"])
    op.create_index("ix_fuel_receipts_status", "fuel_receipts", ["status"])

    # Finalized fuel receipts cannot be updated; fuel receipts cannot be deleted
    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_finalized_receipt_tampering()
        RETURNS TRIGGER AS $$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION 'Fuel receipts cannot be deleted.';
            END IF;
            IF OLD.status = 'FINALIZED' THEN
                RAISE EXCEPTION 'Finalized fuel receipts cannot be modified.';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_immutable_fuel_receipts
            BEFORE UPDATE OR DELETE ON fuel_receipts
            FOR EACH ROW EXECUTE FUNCTION prevent_finalized_receipt_tampering();
        """
    )

    for table in ("fuel_receipts",):
        op.execute(f"GRANT SELECT, INSERT, UPDATE ON TABLE {table} TO bunkos_app;")
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY;")
        op.execute(
            f"""
            CREATE POLICY {table}_isolation ON {table} FOR ALL TO bunkos_app
                USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
                WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);
            CREATE POLICY {table}_migrator ON {table} FOR ALL TO bunkos_migrator USING (true) WITH CHECK (true);
            """
        )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_immutable_fuel_receipts ON fuel_receipts;")
    op.execute("DROP FUNCTION IF EXISTS prevent_finalized_receipt_tampering();")
    op.drop_table("fuel_receipts")
    op.execute("DROP TYPE IF EXISTS fuelreceiptstatus;")