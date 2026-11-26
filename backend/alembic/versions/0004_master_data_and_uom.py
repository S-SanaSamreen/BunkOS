"""0004 master data and units of measure with RLS

Revision ID: 0004_master_data_and_uom
Revises: 0003_identity_and_auth
Create Date: 2026-11-26 10:58:00.000000

"""

from decimal import Decimal
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

# revision identifiers, used by Alembic.
revision: str = "0004_master_data_and_uom"
down_revision: Union[str, None] = "0003_identity_and_auth"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    uom_dim = sa.Enum("VOLUME", "MASS", name="uomdimension", create_type=True)
    prod_cat = sa.Enum(
        "MOTOR_SPIRIT", "HIGH_SPEED_DIESEL", "CRUDE_OIL", "ATF", "LPG", "LUBRICANT", "BIOFUEL",
        name="productcategory", create_type=True
    )

    # 1. Units of Measure
    uom_table = op.create_table(
        "units_of_measure",
        sa.Column("code", sa.String(20), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("dimension", uom_dim, nullable=False),
        sa.Column("is_base_unit", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("factor_to_base", sa.Numeric(18, 8), nullable=False),
        sa.Column("description", sa.String(255), nullable=True),
    )

    # Seed the 6 SRS required units
    op.bulk_insert(
        uom_table,
        [
            {"code": "L", "name": "Litre", "dimension": "VOLUME", "is_base_unit": True, "factor_to_base": Decimal("1.0"), "description": "Base volume unit"},
            {"code": "KL", "name": "Kilolitre", "dimension": "VOLUME", "is_base_unit": False, "factor_to_base": Decimal("1000.0"), "description": "1,000 Litres"},
            {"code": "BBL", "name": "Barrel", "dimension": "VOLUME", "is_base_unit": False, "factor_to_base": Decimal("158.987295"), "description": "42 US Gallons"},
            {"code": "M3", "name": "Cubic Metre", "dimension": "VOLUME", "is_base_unit": False, "factor_to_base": Decimal("1000.0"), "description": "1,000 Litres"},
            {"code": "KG", "name": "Kilogram", "dimension": "MASS", "is_base_unit": True, "factor_to_base": Decimal("1.0"), "description": "Base mass unit"},
            {"code": "MT", "name": "Metric Tonne", "dimension": "MASS", "is_base_unit": False, "factor_to_base": Decimal("1000.0"), "description": "1,000 Kilograms"},
        ],
    )

    # 2. Products
    op.create_table(
        "products",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("category", prod_cat, nullable=False),
        sa.Column("default_uom_code", sa.String(20), sa.ForeignKey("units_of_measure.code"), nullable=False),
        sa.Column("standard_uom_code", sa.String(20), sa.ForeignKey("units_of_measure.code"), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_products_tenant_id", "products", ["tenant_id"])
    op.create_index("ix_products_code", "products", ["code"])

    # 3. Product Grades
    op.create_table(
        "product_grades",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("product_id", UUID(as_uuid=True), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("specification", sa.String(100), nullable=True),
        sa.Column("reference_density_kg_per_l", sa.Numeric(10, 4), nullable=False),
        sa.Column("reference_temp_celsius", sa.Numeric(5, 2), server_default="15.0", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_product_grades_product_id", "product_grades", ["product_id"])
    op.create_index("ix_product_grades_tenant_id", "product_grades", ["tenant_id"])

    # 4. Grants and RLS
    op.execute("GRANT SELECT ON TABLE units_of_measure TO bunkos_app;")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE products TO bunkos_app;")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE product_grades TO bunkos_app;")

    op.execute("ALTER TABLE products ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE products FORCE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE product_grades ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE product_grades FORCE ROW LEVEL SECURITY;")

    # RLS Policies for products and product_grades
    op.execute(
        """
        CREATE POLICY products_isolation ON products FOR ALL TO bunkos_app
            USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
            WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);
        CREATE POLICY products_migrator ON products FOR ALL TO bunkos_migrator USING (true) WITH CHECK (true);

        CREATE POLICY product_grades_isolation ON product_grades FOR ALL TO bunkos_app
            USING (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid)
            WITH CHECK (tenant_id = nullif(current_setting('app.current_tenant_id', true), '')::uuid);
        CREATE POLICY product_grades_migrator ON product_grades FOR ALL TO bunkos_migrator USING (true) WITH CHECK (true);
        """
    )


def downgrade() -> None:
    op.drop_table("product_grades")
    op.drop_table("products")
    op.drop_table("units_of_measure")
    op.execute("DROP TYPE IF EXISTS productcategory;")
    op.execute("DROP TYPE IF EXISTS uomdimension;")
