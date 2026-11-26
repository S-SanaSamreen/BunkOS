"""0002 tenancy hierarchy and trading partner models with RLS

Revision ID: 0002_tenancy_and_partners
Revises: 0001_rls_test
Create Date: 2026-11-26 10:46:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ARRAY, UUID

# revision identifiers, used by Alembic.
revision: str = "0002_tenancy_and_partners"
down_revision: Union[str, None] = "0001_rls_test"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Enums (let create_table handle creation or use create_type=False if already created)
    tenant_type = sa.Enum("PLATFORM", "OMC", "REFINER", "TRADER", "MAIN_DISTRIBUTOR", "DEALER", "SUB_DEALER", "FLEET_CUSTOMER", name="tenanttype", create_type=True)
    tenant_status = sa.Enum("ACTIVE", "SUSPENDED", "TERMINATED", name="tenantstatus", create_type=True)
    node_type = sa.Enum("REFINERY", "TERMINAL", "DEPOT", "STATION", "CUSTOMER_SITE", name="nodetype", create_type=True)
    rel_type = sa.Enum("OMC_DISTRIBUTOR", "DISTRIBUTOR_SUBDEALER", "OMC_DEALER", "SUPPLIER_CUSTOMER", name="relationshiptype", create_type=True)
    rel_status = sa.Enum("PENDING", "ACTIVE", "EXPIRED", "TERMINATED", name="relationshipstatus", create_type=True)

    # 2. Tenants
    op.create_table(
        "tenants",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("slug", sa.String(100), unique=True, nullable=False),
        sa.Column("tenant_type", tenant_type, nullable=False),
        sa.Column("status", tenant_status, server_default="ACTIVE", nullable=False),
        sa.Column("country", sa.String(2), server_default="IN", nullable=False),
        sa.Column("currency", sa.String(3), server_default="INR", nullable=False),
        sa.Column("timezone", sa.String(50), server_default="Asia/Kolkata", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_tenants_slug", "tenants", ["slug"])

    # 3. Enterprises
    op.create_table(
        "enterprises",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("tax_identifier", sa.String(50), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_enterprises_tenant_id", "enterprises", ["tenant_id"])

    # 4. Business Units
    op.create_table(
        "business_units",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("enterprise_id", UUID(as_uuid=True), sa.ForeignKey("enterprises.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_business_units_tenant_id", "business_units", ["tenant_id"])
    op.create_index("ix_business_units_enterprise_id", "business_units", ["enterprise_id"])

    # 5. Legal Entities
    op.create_table(
        "legal_entities",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("business_unit_id", UUID(as_uuid=True), sa.ForeignKey("business_units.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("registration_number", sa.String(100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_legal_entities_tenant_id", "legal_entities", ["tenant_id"])
    op.create_index("ix_legal_entities_business_unit_id", "legal_entities", ["business_unit_id"])

    # 6. Regions
    op.create_table(
        "regions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("legal_entity_id", UUID(as_uuid=True), sa.ForeignKey("legal_entities.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_regions_tenant_id", "regions", ["tenant_id"])
    op.create_index("ix_regions_legal_entity_id", "regions", ["legal_entity_id"])

    # 7. Nodes
    op.create_table(
        "nodes",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("region_id", UUID(as_uuid=True), sa.ForeignKey("regions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("node_type", node_type, nullable=False),
        sa.Column("latitude", sa.Numeric(9, 6), nullable=True),
        sa.Column("longitude", sa.Numeric(9, 6), nullable=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_nodes_tenant_id", "nodes", ["tenant_id"])
    op.create_index("ix_nodes_region_id", "nodes", ["region_id"])

    # 8. Partner Relationships
    op.create_table(
        "partner_relationships",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("source_tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("target_tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("relationship_type", rel_type, nullable=False),
        sa.Column("contract_ref", sa.String(100), nullable=False),
        sa.Column("validity_start", sa.Date(), nullable=False),
        sa.Column("validity_end", sa.Date(), nullable=True),
        sa.Column("status", rel_status, server_default="ACTIVE", nullable=False),
        sa.Column("product_scope", ARRAY(sa.String), server_default="{}", nullable=False),
        sa.Column("credit_limit", sa.Numeric(18, 4), nullable=True),
        sa.Column("credit_terms_days", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_partner_relationships_source", "partner_relationships", ["source_tenant_id"])
    op.create_index("ix_partner_relationships_target", "partner_relationships", ["target_tenant_id"])

    # 9. Data Sharing Policies
    op.create_table(
        "data_sharing_policies",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("relationship_id", UUID(as_uuid=True), sa.ForeignKey("partner_relationships.id", ondelete="CASCADE"), nullable=False),
        sa.Column("policy_name", sa.String(100), nullable=False),
        sa.Column("shared_node_ids", ARRAY(UUID(as_uuid=True)), server_default="{}", nullable=False),
        sa.Column("can_view_inventory", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("can_view_orders", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("can_view_invoices", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("can_view_compliance", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("validity_start", sa.Date(), nullable=False),
        sa.Column("validity_end", sa.Date(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_data_sharing_policies_relationship", "data_sharing_policies", ["relationship_id"])

    # 10. Permissions for bunkos_app
    tables = [
        "tenants", "enterprises", "business_units", "legal_entities",
        "regions", "nodes", "partner_relationships", "data_sharing_policies"
    ]
    for tbl in tables:
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE {tbl} TO bunkos_app;")
        op.execute(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {tbl} FORCE ROW LEVEL SECURITY;")

    # 11. RLS Policies
    # For tenants:
    op.execute(
        """
        CREATE POLICY tenants_isolation ON tenants
            FOR ALL TO bunkos_app
            USING (id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
            WITH CHECK (id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);
        CREATE POLICY tenants_migrator ON tenants FOR ALL TO bunkos_migrator USING (true) WITH CHECK (true);
        """
    )

    # For hierarchy tables (enterprises, business_units, legal_entities, regions):
    hierarchy_tables = ["enterprises", "business_units", "legal_entities", "regions"]
    for tbl in hierarchy_tables:
        op.execute(
            f"""
            CREATE POLICY {tbl}_isolation ON {tbl}
                FOR ALL TO bunkos_app
                USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
                WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);
            CREATE POLICY {tbl}_migrator ON {tbl} FOR ALL TO bunkos_migrator USING (true) WITH CHECK (true);
            """
        )

    # For nodes: Owner can do ALL operations. Partners can SELECT only if shared via active DataSharingPolicy (SRS AC-12)
    op.execute(
        """
        CREATE POLICY nodes_owner ON nodes
            FOR ALL TO bunkos_app
            USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
            WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);

        CREATE POLICY nodes_partner_select ON nodes
            FOR SELECT TO bunkos_app
            USING (
                EXISTS (
                    SELECT 1 FROM data_sharing_policies dsp
                    JOIN partner_relationships pr ON pr.id = dsp.relationship_id
                    WHERE pr.status = 'ACTIVE'
                    AND dsp.is_active = true
                    AND CURRENT_DATE >= pr.validity_start
                    AND (pr.validity_end IS NULL OR CURRENT_DATE <= pr.validity_end)
                    AND CURRENT_DATE >= dsp.validity_start
                    AND (dsp.validity_end IS NULL OR CURRENT_DATE <= dsp.validity_end)
                    AND (
                        pr.source_tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid
                        OR pr.target_tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid
                    )
                    AND nodes.id = ANY(dsp.shared_node_ids)
                )
            );

        CREATE POLICY nodes_migrator ON nodes FOR ALL TO bunkos_migrator USING (true) WITH CHECK (true);
        """
    )

    # For partner relationships: visible to both source and target tenants
    op.execute(
        """
        CREATE POLICY partner_relationships_isolation ON partner_relationships
            FOR ALL TO bunkos_app
            USING (
                source_tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid
                OR target_tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid
            )
            WITH CHECK (
                source_tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid
            );
        CREATE POLICY partner_relationships_migrator ON partner_relationships FOR ALL TO bunkos_migrator USING (true) WITH CHECK (true);
        """
    )

    # For data sharing policies: visible if the user belongs to either source or target of relationship
    op.execute(
        """
        CREATE POLICY data_sharing_policies_isolation ON data_sharing_policies
            FOR ALL TO bunkos_app
            USING (
                EXISTS (
                    SELECT 1 FROM partner_relationships pr
                    WHERE pr.id = data_sharing_policies.relationship_id
                    AND (
                        pr.source_tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid
                        OR pr.target_tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid
                    )
                )
            )
            WITH CHECK (
                EXISTS (
                    SELECT 1 FROM partner_relationships pr
                    WHERE pr.id = data_sharing_policies.relationship_id
                    AND pr.source_tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid
                )
            );
        CREATE POLICY data_sharing_policies_migrator ON data_sharing_policies FOR ALL TO bunkos_migrator USING (true) WITH CHECK (true);
        """
    )


def downgrade() -> None:
    tables = [
        "data_sharing_policies", "partner_relationships", "nodes",
        "regions", "legal_entities", "business_units", "enterprises", "tenants"
    ]
    for tbl in tables:
        op.drop_table(tbl)

    op.execute("DROP TYPE IF EXISTS relationshipstatus;")
    op.execute("DROP TYPE IF EXISTS relationshiptype;")
    op.execute("DROP TYPE IF EXISTS nodetype;")
    op.execute("DROP TYPE IF EXISTS tenantstatus;")
    op.execute("DROP TYPE IF EXISTS tenanttype;")
