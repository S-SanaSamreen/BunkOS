"""0012 compliance items and maintenance requests

Revision ID: 0012_compliance_and_maintenance
Revises: 0011_station_credit
Create Date: 2026-11-27
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision: str = "0012_compliance_and_maintenance"
down_revision: Union[str, None] = "0011_station_credit"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    maintenance_type = sa.Enum(
        "PREVENTIVE", "CORRECTIVE", name="maintenancetype", create_type=True
    )
    maintenance_status = sa.Enum(
        "REPORTED", "ASSIGNED", "IN_PROGRESS", "COMPLETED", "VERIFIED", "CLOSED",
        name="maintenancestatus", create_type=True
    )

    op.create_table(
        "compliance_items",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("node_id", UUID(as_uuid=True), sa.ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("document_id", UUID(as_uuid=True), sa.ForeignKey("documents.id", ondelete="SET NULL"), nullable=True),
        sa.Column("item_type", sa.String(100), nullable=False),
        sa.Column("authority", sa.String(255), nullable=False),
        sa.Column("reference_number", sa.String(100), nullable=True),
        sa.Column("issue_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expiry_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("alert_days", sa.Integer(), server_default="30", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_compliance_items_tenant_id", "compliance_items", ["tenant_id"])
    op.create_index("ix_compliance_items_node_id", "compliance_items", ["node_id"])
    op.create_index("ix_compliance_items_item_type", "compliance_items", ["item_type"])
    op.create_index("ix_compliance_items_expiry_date", "compliance_items", ["expiry_date"])

    op.create_table(
        "maintenance_requests",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("node_id", UUID(as_uuid=True), sa.ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "workflow_instance_id",
            UUID(as_uuid=True),
            sa.ForeignKey("workflow_instances.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("request_number", sa.String(50), nullable=False),
        sa.Column("maintenance_type", maintenance_type, nullable=False),
        sa.Column("status", maintenance_status, server_default="REPORTED", nullable=False),
        sa.Column("asset_type", sa.String(50), nullable=False),
        sa.Column("asset_id", UUID(as_uuid=True), nullable=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("vendor", sa.String(255), nullable=True),
        sa.Column("estimated_cost", sa.Numeric(18, 4), nullable=True),
        sa.Column("actual_cost", sa.Numeric(18, 4), nullable=True),
        sa.Column("reported_by", UUID(as_uuid=True), nullable=True),
        sa.Column("assigned_to", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_maintenance_requests_tenant_id", "maintenance_requests", ["tenant_id"])
    op.create_index("ix_maintenance_requests_node_id", "maintenance_requests", ["node_id"])
    op.create_index("ix_maintenance_requests_request_number", "maintenance_requests", ["request_number"])
    op.create_index("ix_maintenance_requests_status", "maintenance_requests", ["status"])

    # Immutability triggers: compliance items and maintenance requests are controlled records
    op.execute(
        """
        CREATE TRIGGER trg_immutable_compliance_items
            BEFORE DELETE ON compliance_items
            FOR EACH ROW EXECUTE FUNCTION prevent_ledger_tampering();
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_immutable_maintenance_requests
            BEFORE DELETE ON maintenance_requests
            FOR EACH ROW EXECUTE FUNCTION prevent_ledger_tampering();
        """
    )

    for table in ("compliance_items", "maintenance_requests"):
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
    for table in ("maintenance_requests", "compliance_items"):
        op.drop_table(table)
    op.execute("DROP TYPE IF EXISTS maintenancestatus;")
    op.execute("DROP TYPE IF EXISTS maintenancetype;")