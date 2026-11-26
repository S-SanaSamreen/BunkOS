"""0003 identity, roles, permissions and sessions with RLS

Revision ID: 0003_identity_and_auth
Revises: 0002_tenancy_and_partners
Create Date: 2026-11-26 10:51:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

# revision identifiers, used by Alembic.
revision: str = "0003_identity_and_auth"
down_revision: Union[str, None] = "0002_tenancy_and_partners"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    session_status = sa.Enum("ACTIVE", "REVOKED", "EXPIRED", name="sessionstatus", create_type=True)

    # 1. Users
    op.create_table(
        "users",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("email", sa.String(255), unique=True, nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("is_superuser", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"])

    # 2. Permissions
    op.create_table(
        "permissions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("code", sa.String(100), unique=True, nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("domain", sa.String(50), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_permissions_code", "permissions", ["code"])

    # 3. Roles
    op.create_table(
        "roles",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=True),
        sa.Column("code", sa.String(100), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_template", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_roles_tenant_id", "roles", ["tenant_id"])
    op.create_index("ix_roles_code", "roles", ["code"])

    # 4. Role Permissions
    op.create_table(
        "role_permissions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("role_id", UUID(as_uuid=True), sa.ForeignKey("roles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("permission_id", UUID(as_uuid=True), sa.ForeignKey("permissions.id", ondelete="CASCADE"), nullable=False),
    )
    op.create_index("ix_role_permissions_role", "role_permissions", ["role_id"])

    # 5. Role Assignments
    op.create_table(
        "role_assignments",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role_id", UUID(as_uuid=True), sa.ForeignKey("roles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("node_id", UUID(as_uuid=True), sa.ForeignKey("nodes.id", ondelete="CASCADE"), nullable=True),
        sa.Column("region_id", UUID(as_uuid=True), sa.ForeignKey("regions.id", ondelete="CASCADE"), nullable=True),
        sa.Column("validity_start", sa.Date(), server_default=sa.text("CURRENT_DATE"), nullable=False),
        sa.Column("validity_end", sa.Date(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_role_assignments_user", "role_assignments", ["user_id"])
    op.create_index("ix_role_assignments_tenant", "role_assignments", ["tenant_id"])
    op.create_index("ix_role_assignments_node", "role_assignments", ["node_id"])

    # 6. Sessions
    op.create_table(
        "sessions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("refresh_token_hash", sa.String(255), nullable=False),
        sa.Column("device_info", sa.String(255), nullable=True),
        sa.Column("ip_address", sa.String(50), nullable=True),
        sa.Column("status", session_status, server_default="ACTIVE", nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("last_active_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_sessions_user", "sessions", ["user_id"])
    op.create_index("ix_sessions_tenant", "sessions", ["tenant_id"])

    # 7. Grant permissions to bunkos_app
    identity_tables = ["users", "permissions", "roles", "role_permissions", "role_assignments", "sessions"]
    for tbl in identity_tables:
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE {tbl} TO bunkos_app;")
        op.execute(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {tbl} FORCE ROW LEVEL SECURITY;")

    # 8. RLS Policies
    # Users: Allow login lookup by email and reading self
    op.execute(
        """
        CREATE POLICY users_select_all ON users FOR SELECT TO bunkos_app USING (true);
        CREATE POLICY users_mutation ON users FOR ALL TO bunkos_app USING (true) WITH CHECK (true);
        CREATE POLICY users_migrator ON users FOR ALL TO bunkos_migrator USING (true) WITH CHECK (true);
        """
    )

    # Permissions: Global catalog, readable and manageable
    op.execute(
        """
        CREATE POLICY permissions_select ON permissions FOR SELECT TO bunkos_app USING (true);
        CREATE POLICY permissions_mutation ON permissions FOR ALL TO bunkos_app USING (true) WITH CHECK (true);
        CREATE POLICY permissions_migrator ON permissions FOR ALL TO bunkos_migrator USING (true) WITH CHECK (true);
        """
    )

    # Roles: Templates (tenant_id IS NULL) or own tenant's custom roles
    op.execute(
        """
        CREATE POLICY roles_select ON roles FOR SELECT TO bunkos_app
            USING (tenant_id IS NULL OR tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);
        CREATE POLICY roles_mutation ON roles FOR ALL TO bunkos_app
            USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
            WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);
        CREATE POLICY roles_migrator ON roles FOR ALL TO bunkos_migrator USING (true) WITH CHECK (true);
        """
    )

    # Role Permissions: Readable and manageable
    op.execute(
        """
        CREATE POLICY role_permissions_select ON role_permissions FOR SELECT TO bunkos_app USING (true);
        CREATE POLICY role_permissions_mutation ON role_permissions FOR ALL TO bunkos_app USING (true) WITH CHECK (true);
        CREATE POLICY role_permissions_migrator ON role_permissions FOR ALL TO bunkos_migrator USING (true) WITH CHECK (true);
        """
    )

    # Role Assignments: Tenant scoped, queryable during auth resolution
    op.execute(
        """
        CREATE POLICY role_assignments_isolation ON role_assignments FOR ALL TO bunkos_app
            USING (
                tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid
                OR nullif(current_setting('app.current_tenant_id', true), '') IS NULL
            )
            WITH CHECK (
                tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid
            );
        CREATE POLICY role_assignments_migrator ON role_assignments FOR ALL TO bunkos_migrator USING (true) WITH CHECK (true);
        """
    )

    # Sessions: Tenant scoped, queryable by refresh token
    op.execute(
        """
        CREATE POLICY sessions_isolation ON sessions FOR ALL TO bunkos_app
            USING (
                tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid
                OR nullif(current_setting('app.current_tenant_id', true), '') IS NULL
            )
            WITH CHECK (
                tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid
                OR nullif(current_setting('app.current_tenant_id', true), '') IS NULL
            );
        CREATE POLICY sessions_migrator ON sessions FOR ALL TO bunkos_migrator USING (true) WITH CHECK (true);
        """
    )


def downgrade() -> None:
    tables = ["sessions", "role_assignments", "role_permissions", "roles", "permissions", "users"]
    for tbl in tables:
        op.drop_table(tbl)
    op.execute("DROP TYPE IF EXISTS sessionstatus;")
