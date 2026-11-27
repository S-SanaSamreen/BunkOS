"""0013 station audits and audit findings

Revision ID: 0013_station_audit
Revises: 0012_compliance_and_maintenance
Create Date: 2026-11-27
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision: str = "0013_station_audit"
down_revision: Union[str, None] = "0012_compliance_and_maintenance"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    station_audit_status = sa.Enum(
        "DRAFT", "IN_PROGRESS", "PENDING_REVIEW", "CLOSED", name="stationauditstatus", create_type=True
    )
    audit_finding_category = sa.Enum(
        "FUEL", "METER", "SALES", "PAYMENT", "CREDIT", "DOCUMENT", "OPERATIONS",
        name="auditfindingcategory", create_type=True
    )

    op.create_table(
        "station_audits",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("node_id", UUID(as_uuid=True), sa.ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("audit_number", sa.String(50), nullable=False),
        sa.Column("status", station_audit_status, server_default="DRAFT", nullable=False),
        sa.Column("conducted_by", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("audit_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_station_audits_tenant_id", "station_audits", ["tenant_id"])
    op.create_index("ix_station_audits_node_id", "station_audits", ["node_id"])
    op.create_index("ix_station_audits_audit_number", "station_audits", ["audit_number"])
    op.create_index("ix_station_audits_status", "station_audits", ["status"])

    op.create_table(
        "audit_findings",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("audit_id", UUID(as_uuid=True), sa.ForeignKey("station_audits.id", ondelete="CASCADE"), nullable=False),
        sa.Column("category", audit_finding_category, nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("system_value", sa.Numeric(18, 4), nullable=True),
        sa.Column("observed_value", sa.Numeric(18, 4), nullable=True),
        sa.Column("variance", sa.Numeric(18, 4), nullable=True),
        sa.Column("evidence", sa.Text(), nullable=True),
        sa.Column("corrective_action", sa.Text(), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_audit_findings_tenant_id", "audit_findings", ["tenant_id"])
    op.create_index("ix_audit_findings_audit_id", "audit_findings", ["audit_id"])
    op.create_index("ix_audit_findings_category", "audit_findings", ["category"])

    # Immutability triggers: audit records are tamper-evident
    op.execute(
        """
        CREATE TRIGGER trg_immutable_station_audits
            BEFORE DELETE ON station_audits
            FOR EACH ROW EXECUTE FUNCTION prevent_ledger_tampering();
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_immutable_audit_findings
            BEFORE UPDATE OR DELETE ON audit_findings
            FOR EACH ROW EXECUTE FUNCTION prevent_ledger_tampering();
        """
    )

    for table in ("station_audits", "audit_findings"):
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
    for table in ("audit_findings", "station_audits"):
        op.drop_table(table)
    op.execute("DROP TYPE IF EXISTS auditfindingcategory;")
    op.execute("DROP TYPE IF EXISTS stationauditstatus;")