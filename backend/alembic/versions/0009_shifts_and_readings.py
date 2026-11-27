"""0009 shifts, meter readings, reading corrections, shift sales records

Revision ID: 0009_shifts_and_readings
Revises: 0008_station_assets
Create Date: 2026-11-27
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision: str = "0009_shifts_and_readings"
down_revision: Union[str, None] = "0008_station_assets"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    shift_status = sa.Enum("DRAFT", "OPEN", "IN_PROGRESS", "PENDING_VERIFICATION", "VERIFIED", "CLOSED", "EXCEPTION", "CANCELLED", name="shiftstatus", create_type=True)
    reading_type = sa.Enum("OPENING", "CLOSING", name="readingtype", create_type=True)

    op.create_table(
        "shifts",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("node_id", UUID(as_uuid=True), sa.ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("workflow_instance_id", UUID(as_uuid=True), sa.ForeignKey("workflow_instances.id", ondelete="SET NULL"), nullable=True),
        sa.Column("shift_number", sa.String(50), nullable=False),
        sa.Column("status", shift_status, server_default="DRAFT", nullable=False),
        sa.Column("assigned_to", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("open_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("close_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_shifts_tenant_id", "shifts", ["tenant_id"])
    op.create_index("ix_shifts_node_id", "shifts", ["node_id"])
    op.create_index("ix_shifts_shift_number", "shifts", ["shift_number"])
    op.create_index("ix_shifts_status", "shifts", ["status"])

    op.create_table(
        "meter_readings",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("shift_id", UUID(as_uuid=True), sa.ForeignKey("shifts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("nozzle_id", UUID(as_uuid=True), sa.ForeignKey("nozzles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("reading_type", reading_type, nullable=False),
        sa.Column("reading_value", sa.Numeric(18, 4), nullable=False),
        sa.Column("recorded_by", UUID(as_uuid=True), nullable=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("is_corrected", sa.Boolean(), server_default="false", nullable=False),
    )
    op.create_index("ix_meter_readings_tenant_id", "meter_readings", ["tenant_id"])
    op.create_index("ix_meter_readings_shift_id", "meter_readings", ["shift_id"])
    op.create_index("ix_meter_readings_nozzle_id", "meter_readings", ["nozzle_id"])

    # Immutability trigger on meter_readings (append-only, corrections go to reading_corrections)
    op.execute("""
        CREATE TRIGGER trg_immutable_meter_readings
            BEFORE UPDATE OR DELETE ON meter_readings
            FOR EACH ROW EXECUTE FUNCTION prevent_ledger_tampering();
    """)

    op.create_table(
        "reading_corrections",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("reading_id", UUID(as_uuid=True), sa.ForeignKey("meter_readings.id", ondelete="CASCADE"), nullable=False),
        sa.Column("original_value", sa.Numeric(18, 4), nullable=False),
        sa.Column("corrected_value", sa.Numeric(18, 4), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("corrected_by", UUID(as_uuid=True), nullable=True),
        sa.Column("verified_by", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_reading_corrections_tenant_id", "reading_corrections", ["tenant_id"])
    op.create_index("ix_reading_corrections_reading_id", "reading_corrections", ["reading_id"])

    op.create_table(
        "shift_sales_records",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("shift_id", UUID(as_uuid=True), sa.ForeignKey("shifts.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("total_volume_litres", sa.Numeric(18, 4), nullable=False),
        sa.Column("expected_cash", sa.Numeric(18, 4), nullable=False),
        sa.Column("actual_cash", sa.Numeric(18, 4), nullable=False),
        sa.Column("variance", sa.Numeric(18, 4), nullable=False),
        sa.Column("has_exception", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_shift_sales_records_tenant_id", "shift_sales_records", ["tenant_id"])

    op.create_table(
        "payment_breakdowns",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sales_record_id", UUID(as_uuid=True), sa.ForeignKey("shift_sales_records.id", ondelete="CASCADE"), nullable=False),
        sa.Column("payment_method", sa.String(50), nullable=False),
        sa.Column("amount", sa.Numeric(18, 4), nullable=False),
    )
    op.create_index("ix_payment_breakdowns_tenant_id", "payment_breakdowns", ["tenant_id"])
    op.create_index("ix_payment_breakdowns_sales_record_id", "payment_breakdowns", ["sales_record_id"])

    # Immutability triggers: sales records and payment breakdowns are append-only
    op.execute(
        """
        CREATE TRIGGER trg_immutable_shift_sales_records
            BEFORE UPDATE OR DELETE ON shift_sales_records
            FOR EACH ROW EXECUTE FUNCTION prevent_ledger_tampering();
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_immutable_payment_breakdowns
            BEFORE UPDATE OR DELETE ON payment_breakdowns
            FOR EACH ROW EXECUTE FUNCTION prevent_ledger_tampering();
        """
    )

    for table in ("shifts", "meter_readings", "reading_corrections", "shift_sales_records", "payment_breakdowns"):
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
    op.execute("DROP TRIGGER IF EXISTS trg_immutable_meter_readings ON meter_readings;")
    for table in ("payment_breakdowns", "shift_sales_records", "reading_corrections", "meter_readings", "shifts"):
        op.drop_table(table)
    op.execute("DROP TYPE IF EXISTS readingtype;")
    op.execute("DROP TYPE IF EXISTS shiftstatus;")
