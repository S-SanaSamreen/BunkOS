"""0001 create rls test table with forced row level security

Revision ID: 0001_rls_test
Revises: 
Create Date: 2026-11-26 10:40:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

# revision identifiers, used by Alembic.
revision: str = "0001_rls_test"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create test table
    op.create_table(
        "rls_test_entity",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "tenant_id",
            UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "name",
            sa.String(length=255),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_rls_test_entity_tenant_id",
        "rls_test_entity",
        ["tenant_id"],
        unique=False,
    )

    # 2. Grant DML permissions to runtime role bunkos_app
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE rls_test_entity TO bunkos_app;")

    # 3. Enable and FORCE Row-Level Security
    op.execute("ALTER TABLE rls_test_entity ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE rls_test_entity FORCE ROW LEVEL SECURITY;")

    # 4. Create tenant isolation policy for bunkos_app
    # Uses nullif(current_setting('app.current_tenant_id', true), '')::uuid safely
    # If app.current_tenant_id is missing or empty, nullif evaluates to NULL, denying access
    op.execute(
        """
        CREATE POLICY rls_test_entity_tenant_isolation ON rls_test_entity
            FOR ALL
            TO bunkos_app
            USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
            WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);
        """
    )

    # 5. Allow DDL schema owner (bunkos_migrator) maintenance access
    op.execute(
        """
        CREATE POLICY rls_test_entity_migrator ON rls_test_entity
            FOR ALL
            TO bunkos_migrator
            USING (true)
            WITH CHECK (true);
        """
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS rls_test_entity_tenant_isolation ON rls_test_entity;")
    op.execute("DROP POLICY IF EXISTS rls_test_entity_migrator ON rls_test_entity;")
    op.drop_index("ix_rls_test_entity_tenant_id", table_name="rls_test_entity")
    op.drop_table("rls_test_entity")
