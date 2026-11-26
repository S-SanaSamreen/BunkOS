"""0005 quantity and financial ledgers with custody transfer and immutability triggers

Revision ID: 0005_ledgers_and_custody
Revises: 0004_master_data_and_uom
Create Date: 2026-11-26 11:05:00.000000

"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

# revision identifiers, used by Alembic.
revision: str = "0005_ledgers_and_custody"
down_revision: Union[str, None] = "0004_master_data_and_uom"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    inv_event_type = sa.Enum(
        "RECEIPT", "DISPENSE", "TRANSFER_IN", "TRANSFER_OUT", "ADJUSTMENT", "REVERSAL",
        name="inventoryeventtype", create_type=True
    )
    journal_status = sa.Enum("DRAFT", "POSTED", "REVERSED", name="journalstatus", create_type=True)
    entry_type = sa.Enum("DEBIT", "CREDIT", name="entrytype", create_type=True)

    # 1. Inventory Ledger
    op.create_table(
        "inventory_ledger",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("node_id", UUID(as_uuid=True), sa.ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("product_id", UUID(as_uuid=True), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
        sa.Column("batch_id", sa.String(100), nullable=True),
        sa.Column("event_type", inv_event_type, nullable=False),
        sa.Column("original_quantity", sa.Numeric(18, 4), nullable=False),
        sa.Column("original_uom", sa.String(20), nullable=False),
        sa.Column("standardized_quantity", sa.Numeric(18, 4), nullable=False),
        sa.Column("standardized_uom", sa.String(20), nullable=False),
        sa.Column("conversion_factor", sa.Numeric(18, 8), nullable=False),
        sa.Column("reversal_of_id", UUID(as_uuid=True), sa.ForeignKey("inventory_ledger.id"), nullable=True),
        sa.Column("source_ref", sa.String(100), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("created_by", UUID(as_uuid=True), nullable=True),
    )
    op.create_index("ix_inventory_ledger_tenant_id", "inventory_ledger", ["tenant_id"])
    op.create_index("ix_inventory_ledger_node_id", "inventory_ledger", ["node_id"])
    op.create_index("ix_inventory_ledger_product_id", "inventory_ledger", ["product_id"])

    # 2. Custody Transfers
    op.create_table(
        "custody_transfers",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_node_id", UUID(as_uuid=True), sa.ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("destination_node_id", UUID(as_uuid=True), sa.ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("product_id", UUID(as_uuid=True), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
        sa.Column("original_quantity", sa.Numeric(18, 4), nullable=False),
        sa.Column("original_uom", sa.String(20), nullable=False),
        sa.Column("standardized_quantity", sa.Numeric(18, 4), nullable=False),
        sa.Column("standardized_uom", sa.String(20), nullable=False),
        sa.Column("quality_spec_ref", sa.String(100), nullable=True),
        sa.Column("transfer_timestamp", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_custody_transfers_tenant_id", "custody_transfers", ["tenant_id"])
    op.create_index("ix_custody_transfers_source_node_id", "custody_transfers", ["source_node_id"])
    op.create_index("ix_custody_transfers_destination_node_id", "custody_transfers", ["destination_node_id"])

    # 3. Financial Journals
    op.create_table(
        "financial_journals",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("journal_number", sa.String(100), nullable=False),
        sa.Column("posting_date", sa.Date(), nullable=False),
        sa.Column("status", journal_status, server_default="POSTED", nullable=False),
        sa.Column("source_ref", sa.String(100), nullable=False),
        sa.Column("reversal_of_id", UUID(as_uuid=True), sa.ForeignKey("financial_journals.id"), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("created_by", UUID(as_uuid=True), nullable=True),
    )
    op.create_index("ix_financial_journals_tenant_id", "financial_journals", ["tenant_id"])
    op.create_index("ix_financial_journals_journal_number", "financial_journals", ["journal_number"])

    # 4. Financial Journal Lines
    op.create_table(
        "financial_journal_lines",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("journal_id", UUID(as_uuid=True), sa.ForeignKey("financial_journals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("account_code", sa.String(50), nullable=False),
        sa.Column("party_id", UUID(as_uuid=True), nullable=True),
        sa.Column("entry_type", entry_type, nullable=False),
        sa.Column("amount", sa.Numeric(18, 4), nullable=False),
        sa.Column("currency", sa.String(3), server_default="INR", nullable=False),
        sa.Column("description", sa.String(255), nullable=True),
    )
    op.create_index("ix_financial_journal_lines_journal_id", "financial_journal_lines", ["journal_id"])
    op.create_index("ix_financial_journal_lines_tenant_id", "financial_journal_lines", ["tenant_id"])

    # 5. Immutability Trigger Function
    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_ledger_tampering()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION 'Ledger entries are immutable and cannot be updated or deleted. Reversals must be recorded as append-only compensating entries.';
        END;
        $$ LANGUAGE plpgsql;
        """
    )

    op.execute("CREATE TRIGGER trg_immutable_inventory_ledger BEFORE UPDATE OR DELETE ON inventory_ledger FOR EACH ROW EXECUTE FUNCTION prevent_ledger_tampering();")
    op.execute("CREATE TRIGGER trg_immutable_custody_transfers BEFORE UPDATE OR DELETE ON custody_transfers FOR EACH ROW EXECUTE FUNCTION prevent_ledger_tampering();")
    op.execute("CREATE TRIGGER trg_immutable_financial_journal_lines BEFORE UPDATE OR DELETE ON financial_journal_lines FOR EACH ROW EXECUTE FUNCTION prevent_ledger_tampering();")

    # 6. Table Grants
    op.execute("GRANT SELECT, INSERT ON TABLE inventory_ledger TO bunkos_app;")
    op.execute("GRANT SELECT, INSERT ON TABLE custody_transfers TO bunkos_app;")
    op.execute("GRANT SELECT, INSERT, UPDATE ON TABLE financial_journals TO bunkos_app;")
    op.execute("GRANT SELECT, INSERT ON TABLE financial_journal_lines TO bunkos_app;")

    # 7. Enable and Force RLS
    for tbl in ["inventory_ledger", "custody_transfers", "financial_journals", "financial_journal_lines"]:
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
    op.execute("DROP TRIGGER IF EXISTS trg_immutable_financial_journal_lines ON financial_journal_lines;")
    op.execute("DROP TRIGGER IF EXISTS trg_immutable_custody_transfers ON custody_transfers;")
    op.execute("DROP TRIGGER IF EXISTS trg_immutable_inventory_ledger ON inventory_ledger;")
    op.execute("DROP FUNCTION IF EXISTS prevent_ledger_tampering();")

    op.drop_table("financial_journal_lines")
    op.drop_table("financial_journals")
    op.drop_table("custody_transfers")
    op.drop_table("inventory_ledger")

    op.execute("DROP TYPE IF EXISTS entrytype;")
    op.execute("DROP TYPE IF EXISTS journalstatus;")
    op.execute("DROP TYPE IF EXISTS inventoryeventtype;")
