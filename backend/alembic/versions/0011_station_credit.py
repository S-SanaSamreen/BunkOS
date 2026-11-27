"""0011 station credit: credit customers, transactions, payments

Revision ID: 0011_station_credit
Revises: 0010_fuel_receipts
Create Date: 2026-11-27
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision: str = "0011_station_credit"
down_revision: Union[str, None] = "0010_fuel_receipts"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "credit_customers",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("node_id", UUID(as_uuid=True), sa.ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("account_code", sa.String(50), nullable=False),
        sa.Column("credit_limit", sa.Numeric(18, 4), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_credit_customers_tenant_id", "credit_customers", ["tenant_id"])
    op.create_index("ix_credit_customers_node_id", "credit_customers", ["node_id"])
    op.create_index("ix_credit_customers_account_code", "credit_customers", ["account_code"])

    op.create_table(
        "credit_transactions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("customer_id", UUID(as_uuid=True), sa.ForeignKey("credit_customers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("shift_id", UUID(as_uuid=True), sa.ForeignKey("shifts.id", ondelete="SET NULL"), nullable=True),
        sa.Column("amount", sa.Numeric(18, 4), nullable=False),
        sa.Column("volume_litres", sa.Numeric(18, 4), nullable=True),
        sa.Column("description", sa.String(255), nullable=True),
        sa.Column("created_by", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_credit_transactions_tenant_id", "credit_transactions", ["tenant_id"])
    op.create_index("ix_credit_transactions_customer_id", "credit_transactions", ["customer_id"])
    op.create_index("ix_credit_transactions_shift_id", "credit_transactions", ["shift_id"])

    op.create_table(
        "credit_payments",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("customer_id", UUID(as_uuid=True), sa.ForeignKey("credit_customers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("amount", sa.Numeric(18, 4), nullable=False),
        sa.Column("payment_method", sa.String(50), nullable=False),
        sa.Column("reference", sa.String(100), nullable=True),
        sa.Column("received_by", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_credit_payments_tenant_id", "credit_payments", ["tenant_id"])
    op.create_index("ix_credit_payments_customer_id", "credit_payments", ["customer_id"])

    # Immutability triggers: credit transactions and payments are append-only
    op.execute(
        """
        CREATE TRIGGER trg_immutable_credit_transactions
            BEFORE UPDATE OR DELETE ON credit_transactions
            FOR EACH ROW EXECUTE FUNCTION prevent_ledger_tampering();
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_immutable_credit_payments
            BEFORE UPDATE OR DELETE ON credit_payments
            FOR EACH ROW EXECUTE FUNCTION prevent_ledger_tampering();
        """
    )

    for table in ("credit_customers", "credit_transactions", "credit_payments"):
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
    for table in ("credit_payments", "credit_transactions", "credit_customers"):
        op.drop_table(table)