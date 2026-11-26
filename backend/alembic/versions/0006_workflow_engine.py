"""0006 workflow and approvals engine with RLS and audit history

Revision ID: 0006_workflow_engine
Revises: 0005_ledgers_and_custody
Create Date: 2026-11-26 11:10:00.000000

"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

# revision identifiers, used by Alembic.
revision: str = "0006_workflow_engine"
down_revision: Union[str, None] = "0005_ledgers_and_custody"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Workflow Definitions
    op.create_table(
        "workflow_definitions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_workflow_definitions_tenant_id", "workflow_definitions", ["tenant_id"])
    op.create_index("ix_workflow_definitions_code", "workflow_definitions", ["code"])

    # 2. Workflow States
    op.create_table(
        "workflow_states",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("workflow_definition_id", UUID(as_uuid=True), sa.ForeignKey("workflow_definitions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("is_initial", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("is_terminal", sa.Boolean(), server_default="false", nullable=False),
    )
    op.create_index("ix_workflow_states_tenant_id", "workflow_states", ["tenant_id"])
    op.create_index("ix_workflow_states_definition_id", "workflow_states", ["workflow_definition_id"])
    op.create_index("ix_workflow_states_code", "workflow_states", ["code"])

    # 3. Workflow Transitions
    op.create_table(
        "workflow_transitions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("workflow_definition_id", UUID(as_uuid=True), sa.ForeignKey("workflow_definitions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("from_state_id", UUID(as_uuid=True), sa.ForeignKey("workflow_states.id", ondelete="CASCADE"), nullable=False),
        sa.Column("to_state_id", UUID(as_uuid=True), sa.ForeignKey("workflow_states.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("required_permission", sa.String(100), nullable=True),
        sa.Column("requires_approval", sa.Boolean(), server_default="false", nullable=False),
    )
    op.create_index("ix_workflow_transitions_tenant_id", "workflow_transitions", ["tenant_id"])
    op.create_index("ix_workflow_transitions_from_state", "workflow_transitions", ["from_state_id"])
    op.create_index("ix_workflow_transitions_to_state", "workflow_transitions", ["to_state_id"])

    # 4. Approval Rules
    op.create_table(
        "approval_rules",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("workflow_definition_id", UUID(as_uuid=True), sa.ForeignKey("workflow_definitions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("rule_name", sa.String(100), nullable=False),
        sa.Column("threshold_type", sa.String(50), nullable=False),
        sa.Column("threshold_value", sa.Numeric(18, 4), nullable=False),
        sa.Column("approver_role_code", sa.String(50), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
    )
    op.create_index("ix_approval_rules_tenant_id", "approval_rules", ["tenant_id"])
    op.create_index("ix_approval_rules_definition_id", "approval_rules", ["workflow_definition_id"])

    # 5. Workflow Instances
    op.create_table(
        "workflow_instances",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("workflow_definition_id", UUID(as_uuid=True), sa.ForeignKey("workflow_definitions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("current_state_id", UUID(as_uuid=True), sa.ForeignKey("workflow_states.id", ondelete="CASCADE"), nullable=False),
        sa.Column("entity_type", sa.String(50), nullable=False),
        sa.Column("entity_id", UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("created_by", UUID(as_uuid=True), nullable=True),
    )
    op.create_index("ix_workflow_instances_tenant_id", "workflow_instances", ["tenant_id"])
    op.create_index("ix_workflow_instances_entity", "workflow_instances", ["entity_type", "entity_id"])

    # 6. Workflow History
    op.create_table(
        "workflow_history",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("instance_id", UUID(as_uuid=True), sa.ForeignKey("workflow_instances.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("from_state_id", UUID(as_uuid=True), sa.ForeignKey("workflow_states.id"), nullable=True),
        sa.Column("to_state_id", UUID(as_uuid=True), sa.ForeignKey("workflow_states.id"), nullable=False),
        sa.Column("actor_id", UUID(as_uuid=True), nullable=True),
        sa.Column("comments", sa.Text(), nullable=True),
        sa.Column("metadata_snapshot", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_workflow_history_tenant_id", "workflow_history", ["tenant_id"])
    op.create_index("ix_workflow_history_instance_id", "workflow_history", ["instance_id"])

    # 7. Immutability for Workflow History
    op.execute("CREATE TRIGGER trg_immutable_workflow_history BEFORE UPDATE OR DELETE ON workflow_history FOR EACH ROW EXECUTE FUNCTION prevent_ledger_tampering();")

    # 8. Grants
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE workflow_definitions TO bunkos_app;")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE workflow_states TO bunkos_app;")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE workflow_transitions TO bunkos_app;")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE approval_rules TO bunkos_app;")
    op.execute("GRANT SELECT, INSERT, UPDATE ON TABLE workflow_instances TO bunkos_app;")
    op.execute("GRANT SELECT, INSERT ON TABLE workflow_history TO bunkos_app;")

    # 9. RLS
    for tbl in ["workflow_definitions", "workflow_states", "workflow_transitions", "approval_rules", "workflow_instances", "workflow_history"]:
        op.execute(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {tbl} FORCE ROW LEVEL SECURITY;")
        op.execute(
            f"""
            CREATE POLICY {tbl}_isolation ON {tbl} FOR ALL TO bunkos_app
                USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
                WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);
            CREATE POLICY {tbl}_migrator ON {tbl} FOR ALL TO bunkos_migrator USING (true) WITH CHECK (true);
            """
        )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_immutable_workflow_history ON workflow_history;")
    op.drop_table("workflow_history")
    op.drop_table("workflow_instances")
    op.drop_table("approval_rules")
    op.drop_table("workflow_transitions")
    op.drop_table("workflow_states")
    op.drop_table("workflow_definitions")
