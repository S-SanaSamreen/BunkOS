"""0014 distribution network, pricing, indents and party ledger

Revision ID: 0014_distribution_network
Revises: 0013_station_audit
Create Date: 2026-11-27
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ARRAY, UUID

revision: str = "0014_distribution_network"
down_revision: Union[str, None] = "0013_station_audit"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── Enums ──────────────────────────────────────────────────────────────────
    agreement_type = sa.Enum("DEALERSHIP", "DISTRIBUTORSHIP", "SUB_DEALERSHIP", "SUPPLY_CONTRACT", name="agreementtype", create_type=True)
    agreement_status = sa.Enum("DRAFT", "PENDING_APPROVAL", "ACTIVE", "SUSPENDED", "TERMINATED", "EXPIRED", name="agreementstatus", create_type=True)
    credit_profile_status = sa.Enum("ACTIVE", "SUSPENDED", "BLOCKED_OVERDUE", name="creditprofilestatus", create_type=True)
    guarantee_status = sa.Enum("ACTIVE", "EXPIRED", "INVOKED", "RELEASED", name="guaranteestatus", create_type=True)
    tax_type = sa.Enum("EXCISE", "VAT", "GST", "CESS", name="taxtype", create_type=True)
    tax_rate_type = sa.Enum("PERCENTAGE", "SPECIFIC_PER_UNIT", name="taxratetype", create_type=True)
    price_revision_status = sa.Enum("DRAFT", "PENDING_APPROVAL", "APPROVED", "REJECTED", "EFFECTIVE", "SUPERSEDED", name="pricerevisionstatus", create_type=True)
    indent_status = sa.Enum("INDENT", "VALIDATION", "CREDIT_CHECK", "ALLOCATION", "APPROVAL", "DISPATCH_ORDER", "LOADING", "IN_TRANSIT", "RECEIVED", "INVOICED", "CLOSED", "CANCELLED", name="indentstatus", create_type=True)
    alert_severity = sa.Enum("LOW", "MEDIUM", "HIGH", "CRITICAL", name="alertseverity", create_type=True)
    party_entry_type = sa.Enum("INVOICE", "PAYMENT", "CREDIT_NOTE", "DEBIT_NOTE", "ADJUSTMENT", name="partyentrytype", create_type=True)
    invoice_status = sa.Enum("DRAFT", "ISSUED", "PARTIALLY_PAID", "PAID", "OVERDUE", "CANCELLED", name="invoicestatus", create_type=True)
    payment_method = sa.Enum("BANK_TRANSFER", "ADVANCE", "CHEQUE", "UPI", name="paymentmethod", create_type=True)

    # ── 1. NET Tables ─────────────────────────────────────────────────────────
    op.create_table(
        "partner_agreements",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("relationship_id", UUID(as_uuid=True), sa.ForeignKey("partner_relationships.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("agreement_number", sa.String(50), nullable=False, index=True),
        sa.Column("agreement_type", agreement_type, nullable=False),
        sa.Column("status", agreement_status, server_default="DRAFT", nullable=False),
        sa.Column("validity_start", sa.Date(), nullable=False),
        sa.Column("validity_end", sa.Date(), nullable=True),
        sa.Column("product_scope", ARRAY(UUID(as_uuid=True)), server_default="{}", nullable=False),
        sa.Column("terms_and_conditions", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "credit_profiles",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("partner_id", UUID(as_uuid=True), sa.ForeignKey("partner_relationships.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("credit_limit", sa.Numeric(18, 4), server_default="0.0000", nullable=False),
        sa.Column("credit_days", sa.Integer(), server_default="15", nullable=False),
        sa.Column("temporary_enhancement_limit", sa.Numeric(18, 4), nullable=True),
        sa.Column("enhancement_expiry", sa.Date(), nullable=True),
        sa.Column("is_blocked_overdue", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("status", credit_profile_status, server_default="ACTIVE", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "bank_guarantees",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("partner_id", UUID(as_uuid=True), sa.ForeignKey("partner_relationships.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("bg_number", sa.String(100), nullable=False, index=True),
        sa.Column("issuing_bank", sa.String(255), nullable=False),
        sa.Column("amount", sa.Numeric(18, 4), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("expiry_date", sa.Date(), nullable=False, index=True),
        sa.Column("claim_period_days", sa.Integer(), server_default="30", nullable=False),
        sa.Column("status", guarantee_status, server_default="ACTIVE", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "security_deposits",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("partner_id", UUID(as_uuid=True), sa.ForeignKey("partner_relationships.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("reference_number", sa.String(100), nullable=False, index=True),
        sa.Column("amount", sa.Numeric(18, 4), nullable=False),
        sa.Column("deposit_date", sa.Date(), nullable=False),
        sa.Column("interest_bearing", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("interest_rate", sa.Numeric(6, 4), nullable=True),
        sa.Column("status", guarantee_status, server_default="ACTIVE", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "territory_outlet_mappings",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("region_id", UUID(as_uuid=True), sa.ForeignKey("regions.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("node_id", UUID(as_uuid=True), sa.ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("effective_to", sa.Date(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ── 2. PRC Tables ─────────────────────────────────────────────────────────
    op.create_table(
        "price_build_ups",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("product_id", UUID(as_uuid=True), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("location_node_id", UUID(as_uuid=True), sa.ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("base_rate_per_litre", sa.Numeric(18, 4), nullable=False),
        sa.Column("freight_rate_per_litre", sa.Numeric(18, 4), server_default="0.0000", nullable=False),
        sa.Column("dealer_margin_per_litre", sa.Numeric(18, 4), server_default="0.0000", nullable=False),
        sa.Column("effective_from", sa.DateTime(timezone=True), nullable=False, index=True),
        sa.Column("effective_to", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", price_revision_status, server_default="DRAFT", nullable=False),
        sa.Column("approved_by", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "tax_rules",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("jurisdiction_code", sa.String(50), nullable=False, index=True),
        sa.Column("product_id", UUID(as_uuid=True), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("tax_type", tax_type, nullable=False),
        sa.Column("rate_type", tax_rate_type, nullable=False),
        sa.Column("rate_value", sa.Numeric(18, 4), nullable=False),
        sa.Column("effective_from", sa.DateTime(timezone=True), nullable=False, index=True),
        sa.Column("effective_to", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "margin_schedules",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("product_id", UUID(as_uuid=True), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("slab_min_kl", sa.Numeric(18, 4), server_default="0.0000", nullable=False),
        sa.Column("slab_max_kl", sa.Numeric(18, 4), nullable=True),
        sa.Column("margin_rate_per_litre", sa.Numeric(18, 4), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("effective_to", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "pricing_schemes",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("scheme_code", sa.String(50), nullable=False, index=True),
        sa.Column("scheme_name", sa.String(255), nullable=False),
        sa.Column("target_volume_kl", sa.Numeric(18, 4), nullable=False),
        sa.Column("rebate_per_litre", sa.Numeric(18, 4), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ── 3. IND Tables ─────────────────────────────────────────────────────────
    op.create_table(
        "indent_headers",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("indent_number", sa.String(50), nullable=False, unique=True, index=True),
        sa.Column("source_node_id", UUID(as_uuid=True), sa.ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("destination_node_id", UUID(as_uuid=True), sa.ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("partner_id", UUID(as_uuid=True), sa.ForeignKey("partner_relationships.id", ondelete="SET NULL"), nullable=True, index=True),
        sa.Column("status", indent_status, server_default="INDENT", nullable=False, index=True),
        sa.Column("requested_delivery_date", sa.Date(), nullable=False),
        sa.Column("total_volume_litres", sa.Numeric(18, 4), server_default="0.0000", nullable=False),
        sa.Column("estimated_amount", sa.Numeric(18, 4), server_default="0.0000", nullable=False),
        sa.Column("created_by", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("workflow_instance_id", UUID(as_uuid=True), sa.ForeignKey("workflow_instances.id", ondelete="SET NULL"), nullable=True),
        sa.Column("cancellation_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "indent_items",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("indent_id", UUID(as_uuid=True), sa.ForeignKey("indent_headers.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("product_id", UUID(as_uuid=True), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("requested_quantity_litres", sa.Numeric(18, 4), nullable=False),
        sa.Column("allocated_quantity_litres", sa.Numeric(18, 4), server_default="0.0000", nullable=False),
        sa.Column("unit_price", sa.Numeric(18, 4), server_default="0.0000", nullable=False),
        sa.Column("tax_amount", sa.Numeric(18, 4), server_default="0.0000", nullable=False),
        sa.Column("total_amount", sa.Numeric(18, 4), server_default="0.0000", nullable=False),
    )

    op.create_table(
        "allocation_quotas",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("node_id", UUID(as_uuid=True), sa.ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("product_id", UUID(as_uuid=True), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("period_month", sa.Integer(), nullable=False),
        sa.Column("period_year", sa.Integer(), nullable=False),
        sa.Column("allocated_quota_litres", sa.Numeric(18, 4), nullable=False),
        sa.Column("utilized_quota_litres", sa.Numeric(18, 4), server_default="0.0000", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "dry_out_alerts",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("node_id", UUID(as_uuid=True), sa.ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("tank_id", UUID(as_uuid=True), sa.ForeignKey("storage_tanks.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("product_id", UUID(as_uuid=True), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("current_stock_litres", sa.Numeric(18, 4), nullable=False),
        sa.Column("daily_run_rate_litres", sa.Numeric(18, 4), nullable=False),
        sa.Column("projected_hours_to_dry_out", sa.Numeric(8, 2), nullable=False),
        sa.Column("severity", alert_severity, server_default="HIGH", nullable=False),
        sa.Column("is_resolved", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("triggered_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
    )

    # ── 4. FIN Tables ─────────────────────────────────────────────────────────
    op.create_table(
        "party_ledger_entries",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("partner_id", UUID(as_uuid=True), sa.ForeignKey("partner_relationships.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("entry_date", sa.Date(), nullable=False, index=True),
        sa.Column("entry_type", party_entry_type, nullable=False),
        sa.Column("document_number", sa.String(100), nullable=False, index=True),
        sa.Column("debit_amount", sa.Numeric(18, 4), server_default="0.0000", nullable=False),
        sa.Column("credit_amount", sa.Numeric(18, 4), server_default="0.0000", nullable=False),
        sa.Column("running_balance", sa.Numeric(18, 4), nullable=False),
        sa.Column("reference", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "commercial_invoices",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("invoice_number", sa.String(100), nullable=False, unique=True, index=True),
        sa.Column("indent_id", UUID(as_uuid=True), sa.ForeignKey("indent_headers.id", ondelete="SET NULL"), nullable=True, index=True),
        sa.Column("partner_id", UUID(as_uuid=True), sa.ForeignKey("partner_relationships.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("invoice_date", sa.Date(), nullable=False, index=True),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("subtotal_amount", sa.Numeric(18, 4), nullable=False),
        sa.Column("tax_amount", sa.Numeric(18, 4), server_default="0.0000", nullable=False),
        sa.Column("total_amount", sa.Numeric(18, 4), nullable=False),
        sa.Column("paid_amount", sa.Numeric(18, 4), server_default="0.0000", nullable=False),
        sa.Column("status", invoice_status, server_default="ISSUED", nullable=False, index=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "commercial_invoice_items",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("invoice_id", UUID(as_uuid=True), sa.ForeignKey("commercial_invoices.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("product_id", UUID(as_uuid=True), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("quantity_litres", sa.Numeric(18, 4), nullable=False),
        sa.Column("unit_price", sa.Numeric(18, 4), nullable=False),
        sa.Column("base_amount", sa.Numeric(18, 4), nullable=False),
        sa.Column("tax_amount", sa.Numeric(18, 4), server_default="0.0000", nullable=False),
        sa.Column("total_amount", sa.Numeric(18, 4), nullable=False),
    )

    op.create_table(
        "commercial_payments",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("partner_id", UUID(as_uuid=True), sa.ForeignKey("partner_relationships.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("payment_number", sa.String(100), nullable=False, unique=True, index=True),
        sa.Column("payment_date", sa.Date(), nullable=False, index=True),
        sa.Column("payment_method", payment_method, nullable=False),
        sa.Column("amount", sa.Numeric(18, 4), nullable=False),
        sa.Column("reference_number", sa.String(100), nullable=False),
        sa.Column("unallocated_amount", sa.Numeric(18, 4), server_default="0.0000", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ── 5. RLS Policies on all 17 Tables ──────────────────────────────────────
    tables = [
        "partner_agreements",
        "credit_profiles",
        "bank_guarantees",
        "security_deposits",
        "territory_outlet_mappings",
        "price_build_ups",
        "tax_rules",
        "margin_schedules",
        "pricing_schemes",
        "indent_headers",
        "indent_items",
        "allocation_quotas",
        "dry_out_alerts",
        "party_ledger_entries",
        "commercial_invoices",
        "commercial_invoice_items",
        "commercial_payments",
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

    # ── 6. Party Ledger Immutability Trigger ──────────────────────────────────
    # Prevents UPDATE or DELETE on party_ledger_entries (Audit / Anti-fraud)
    op.execute("""
        CREATE TRIGGER trg_prevent_party_ledger_tampering
        BEFORE UPDATE OR DELETE ON party_ledger_entries
        FOR EACH ROW
        EXECUTE FUNCTION prevent_ledger_tampering();
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_prevent_party_ledger_tampering ON party_ledger_entries;")

    tables = [
        "commercial_payments",
        "commercial_invoice_items",
        "commercial_invoices",
        "party_ledger_entries",
        "dry_out_alerts",
        "allocation_quotas",
        "indent_items",
        "indent_headers",
        "pricing_schemes",
        "margin_schedules",
        "tax_rules",
        "price_build_ups",
        "territory_outlet_mappings",
        "security_deposits",
        "bank_guarantees",
        "credit_profiles",
        "partner_agreements",
    ]

    for tbl in tables:
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{tbl} ON {tbl};")
        op.drop_table(tbl)

    enums = [
        "paymentmethod",
        "invoicestatus",
        "partyentrytype",
        "alertseverity",
        "indentstatus",
        "pricerevisionstatus",
        "taxratetype",
        "taxtype",
        "guaranteestatus",
        "creditprofilestatus",
        "agreementstatus",
        "agreementtype",
    ]
    for en in enums:
        op.execute(f"DROP TYPE IF EXISTS {en};")
