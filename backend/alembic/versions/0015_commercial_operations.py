"""0015 commercial operations (B2B fleet, cards, bulk contracts, dispense auths, B2B ledger)

Revision ID: 0015_commercial_operations
Revises: 0014_distribution_network
Create Date: 2026-11-27
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ARRAY, UUID

revision: str = "0015_commercial_operations"
down_revision: Union[str, None] = "0014_distribution_network"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    b2b_account_status = sa.Enum("ACTIVE", "SUSPENDED", "CLOSED", name="b2baccountstatus", create_type=True)
    fleet_asset_status = sa.Enum("ACTIVE", "BLOCKED", "EXPIRED", name="fleetassetstatus", create_type=True)
    contract_status = sa.Enum("DRAFT", "ACTIVE", "EXPIRED", "TERMINATED", name="contractstatus", create_type=True)
    auth_status = sa.Enum("AUTHORIZED", "CAPTURED", "DECLINED", "CANCELLED", name="authstatus", create_type=True)
    b2b_ledger_entry_type = sa.Enum("DISPENSE", "BULK_SUPPLY", "PAYMENT", "ADJUSTMENT", name="b2bledgerentrytype", create_type=True)

    op.create_table(
        "b2b_accounts",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("account_code", sa.String(50), nullable=False, index=True),
        sa.Column("company_name", sa.String(255), nullable=False),
        sa.Column("tax_id", sa.String(50), nullable=True),
        sa.Column("credit_limit", sa.Numeric(18, 4), server_default="0.0000", nullable=False),
        sa.Column("current_balance", sa.Numeric(18, 4), server_default="0.0000", nullable=False),
        sa.Column("billing_cycle_days", sa.Integer(), server_default="30", nullable=False),
        sa.Column("status", b2b_account_status, server_default="ACTIVE", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "fleet_vehicles",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("account_id", UUID(as_uuid=True), sa.ForeignKey("b2b_accounts.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("registration_number", sa.String(50), nullable=False, index=True),
        sa.Column("vehicle_type", sa.String(50), server_default="TRUCK", nullable=False),
        sa.Column("allowed_product_codes", ARRAY(sa.String(50)), server_default="{}", nullable=False),
        sa.Column("monthly_limit_litres", sa.Numeric(18, 4), server_default="5000.0000", nullable=False),
        sa.Column("status", fleet_asset_status, server_default="ACTIVE", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "fuel_cards",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("account_id", UUID(as_uuid=True), sa.ForeignKey("b2b_accounts.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("vehicle_id", UUID(as_uuid=True), sa.ForeignKey("fleet_vehicles.id", ondelete="SET NULL"), nullable=True, index=True),
        sa.Column("card_number", sa.String(50), nullable=False, index=True),
        sa.Column("daily_limit_amount", sa.Numeric(18, 4), server_default="50000.0000", nullable=False),
        sa.Column("status", fleet_asset_status, server_default="ACTIVE", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "bulk_supply_contracts",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("account_id", UUID(as_uuid=True), sa.ForeignKey("b2b_accounts.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("product_id", UUID(as_uuid=True), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("contract_number", sa.String(50), nullable=False, index=True),
        sa.Column("committed_volume_kl", sa.Numeric(18, 4), nullable=False),
        sa.Column("contracted_rate_per_litre", sa.Numeric(18, 4), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("valid_to", sa.Date(), nullable=True),
        sa.Column("status", contract_status, server_default="ACTIVE", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "fleet_dispense_authorizations",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("auth_code", sa.String(50), nullable=False, index=True),
        sa.Column("account_id", UUID(as_uuid=True), sa.ForeignKey("b2b_accounts.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("vehicle_id", UUID(as_uuid=True), sa.ForeignKey("fleet_vehicles.id", ondelete="SET NULL"), nullable=True),
        sa.Column("card_id", UUID(as_uuid=True), sa.ForeignKey("fuel_cards.id", ondelete="SET NULL"), nullable=True),
        sa.Column("node_id", UUID(as_uuid=True), sa.ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("product_id", UUID(as_uuid=True), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
        sa.Column("quantity_litres", sa.Numeric(18, 4), nullable=False),
        sa.Column("unit_price", sa.Numeric(18, 4), nullable=False),
        sa.Column("total_amount", sa.Numeric(18, 4), nullable=False),
        sa.Column("status", auth_status, server_default="CAPTURED", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "b2b_ledger_entries",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("account_id", UUID(as_uuid=True), sa.ForeignKey("b2b_accounts.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("entry_date", sa.Date(), nullable=False),
        sa.Column("entry_type", b2b_ledger_entry_type, nullable=False),
        sa.Column("document_number", sa.String(50), nullable=False),
        sa.Column("debit_amount", sa.Numeric(18, 4), server_default="0.0000", nullable=False),
        sa.Column("credit_amount", sa.Numeric(18, 4), server_default="0.0000", nullable=False),
        sa.Column("running_balance", sa.Numeric(18, 4), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    tables = [
        "b2b_accounts",
        "fleet_vehicles",
        "fuel_cards",
        "bulk_supply_contracts",
        "fleet_dispense_authorizations",
        "b2b_ledger_entries",
    ]
    for tbl in tables:
        op.execute(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {tbl} FORCE ROW LEVEL SECURITY;")
        op.execute(f"""
            CREATE POLICY tenant_isolation_{tbl} ON {tbl}
                FOR ALL
                TO bunkos_app
                USING (tenant_id = current_setting('app.current_tenant_id', true)::uuid)
                WITH CHECK (tenant_id = current_setting('app.current_tenant_id', true)::uuid);
        """)

    op.execute("""
        CREATE TRIGGER trg_prevent_b2b_ledger_tampering
        BEFORE UPDATE OR DELETE ON b2b_ledger_entries
        FOR EACH ROW
        EXECUTE FUNCTION prevent_ledger_tampering();
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_prevent_b2b_ledger_tampering ON b2b_ledger_entries;")

    tables = [
        "b2b_ledger_entries",
        "fleet_dispense_authorizations",
        "bulk_supply_contracts",
        "fuel_cards",
        "fleet_vehicles",
        "b2b_accounts",
    ]
    for tbl in tables:
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{tbl} ON {tbl};")
        op.drop_table(tbl)

    enums = [
        "b2bledgerentrytype",
        "authstatus",
        "contractstatus",
        "fleetassetstatus",
        "b2baccountstatus",
    ]
    for en in enums:
        op.execute(f"DROP TYPE IF EXISTS {en};")
