"""0017 - Refinery & Trade tables (Phase 5).

Creates:
  - crude_cargoes          (CRD: cargo records, tracking, receipt)
  - refinery_runs          (REF: processing runs, product yield)
  - product_batches        (REF: released product batches with quality status)
  - trade_deals            (TRD: purchase/sale deals)
  - customs_entries        (TRD: customs documentation & milestones)
  - batch_genealogy_links  (TRC: forward/backward trace links)
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0017_refinery_trade"
down_revision = "0016_supply_logistics"
branch_labels = None
depends_on = None

_RLS_POLICY = """
    CREATE POLICY tenant_isolation ON {table}
    USING (tenant_id = current_setting('app.tenant_id', TRUE)::uuid)
    WITH CHECK (tenant_id = current_setting('app.tenant_id', TRUE)::uuid)
"""


def _apply_rls(table: str) -> None:
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(_RLS_POLICY.format(table=table))
    op.execute(f"GRANT ALL ON {table} TO bunkos_app")


def upgrade() -> None:
    # ------------------------------------------------------------------ #
    #  crude_cargoes  (CRD-01 to CRD-07)
    # ------------------------------------------------------------------ #
    op.create_table(
        "crude_cargoes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("cargo_number", sa.String(50), nullable=False),
        sa.Column("crude_grade", sa.String(100), nullable=False),
        sa.Column("vessel_name", sa.String(100), nullable=True),
        sa.Column("voyage_number", sa.String(50), nullable=True),
        sa.Column("load_port", sa.String(100), nullable=True),
        sa.Column("discharge_port", sa.String(100), nullable=True),
        sa.Column("bl_quantity_mt", sa.Numeric(14, 4), nullable=True),
        sa.Column("bl_quantity_bbl", sa.Numeric(14, 4), nullable=True),
        sa.Column("shore_received_mt", sa.Numeric(14, 4), nullable=True),
        sa.Column("outturn_loss_mt", sa.Numeric(14, 4), nullable=True),
        sa.Column("api_gravity", sa.Numeric(6, 3), nullable=True),
        sa.Column("sulphur_pct", sa.Numeric(6, 4), nullable=True),
        sa.Column("laycan_start", sa.Date, nullable=True),
        sa.Column("laycan_end", sa.Date, nullable=True),
        sa.Column("discharge_date", sa.Date, nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="NOMINATED"),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.UniqueConstraint("cargo_number", "tenant_id", name="uq_cargo_number_tenant"),
    )
    op.create_index("ix_crude_cargoes_tenant_id", "crude_cargoes", ["tenant_id"])
    op.create_index("ix_crude_cargoes_status", "crude_cargoes", ["status"])
    _apply_rls("crude_cargoes")

    # ------------------------------------------------------------------ #
    #  refinery_runs  (REF-02, REF-03, REF-05)
    # ------------------------------------------------------------------ #
    op.create_table(
        "refinery_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("run_number", sa.String(50), nullable=False),
        sa.Column("cargo_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("crude_cargoes.id", ondelete="SET NULL"), nullable=True),
        sa.Column("crude_grade", sa.String(100), nullable=False),
        sa.Column("crude_charged_mt", sa.Numeric(14, 4), nullable=False),
        sa.Column("run_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("run_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="IN_PROGRESS"),
        # Yield columns (MT) — one per major product stream
        sa.Column("yield_petrol_mt", sa.Numeric(14, 4), nullable=True),
        sa.Column("yield_diesel_mt", sa.Numeric(14, 4), nullable=True),
        sa.Column("yield_atf_mt", sa.Numeric(14, 4), nullable=True),
        sa.Column("yield_lpg_mt", sa.Numeric(14, 4), nullable=True),
        sa.Column("yield_fuel_oil_mt", sa.Numeric(14, 4), nullable=True),
        sa.Column("yield_other_mt", sa.Numeric(14, 4), nullable=True),
        sa.Column("fuel_and_loss_mt", sa.Numeric(14, 4), nullable=True),
        sa.Column("mass_balance_variance_mt", sa.Numeric(14, 4), nullable=True),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.UniqueConstraint("run_number", "tenant_id", name="uq_run_number_tenant"),
    )
    op.create_index("ix_refinery_runs_tenant_id", "refinery_runs", ["tenant_id"])
    op.create_index("ix_refinery_runs_status", "refinery_runs", ["status"])
    _apply_rls("refinery_runs")

    # ------------------------------------------------------------------ #
    #  product_batches  (REF-04, REF-06, REF-09, TRC-01)
    # ------------------------------------------------------------------ #
    op.create_table(
        "product_batches",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("batch_number", sa.String(50), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("refinery_runs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
        sa.Column("quantity_mt", sa.Numeric(14, 4), nullable=False),
        sa.Column("quantity_kl", sa.Numeric(14, 4), nullable=True),
        sa.Column("density_at_15c", sa.Numeric(8, 6), nullable=True),
        # Quality
        sa.Column("lab_result_summary", sa.Text, nullable=True),
        sa.Column("quality_status", sa.String(20), nullable=False, server_default="PENDING"),
        sa.Column("released_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("released_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("hold_reason", sa.Text, nullable=True),
        sa.Column("production_date", sa.Date, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.UniqueConstraint("batch_number", "tenant_id", name="uq_batch_number_tenant"),
        sa.CheckConstraint("quality_status IN ('PENDING','APPROVED','REJECTED','ON_HOLD')", name="ck_batch_quality_status"),
    )
    op.create_index("ix_product_batches_tenant_id", "product_batches", ["tenant_id"])
    op.create_index("ix_product_batches_quality_status", "product_batches", ["quality_status"])
    _apply_rls("product_batches")

    # ------------------------------------------------------------------ #
    #  trade_deals  (TRD-01, TRD-06, TRD-08)
    # ------------------------------------------------------------------ #
    op.create_table(
        "trade_deals",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("deal_number", sa.String(50), nullable=False),
        sa.Column("deal_type", sa.String(20), nullable=False),  # PURCHASE | SALE
        sa.Column("counterparty_name", sa.String(200), nullable=False),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
        sa.Column("quantity_mt", sa.Numeric(14, 4), nullable=False),
        sa.Column("quantity_tolerance_pct", sa.Numeric(6, 4), nullable=True),
        sa.Column("price_basis", sa.String(100), nullable=True),
        sa.Column("incoterms", sa.String(20), nullable=True),
        sa.Column("currency", sa.String(10), nullable=False, server_default="USD"),
        sa.Column("unit_price", sa.Numeric(14, 4), nullable=True),
        sa.Column("delivery_window_start", sa.Date, nullable=True),
        sa.Column("delivery_window_end", sa.Date, nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="OPEN"),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.UniqueConstraint("deal_number", "tenant_id", name="uq_deal_number_tenant"),
        sa.CheckConstraint("deal_type IN ('PURCHASE','SALE')", name="ck_deal_type"),
        sa.CheckConstraint("status IN ('OPEN','CONFIRMED','EXECUTED','CANCELLED','DISPUTED')", name="ck_deal_status"),
    )
    op.create_index("ix_trade_deals_tenant_id", "trade_deals", ["tenant_id"])
    op.create_index("ix_trade_deals_status", "trade_deals", ["status"])
    _apply_rls("trade_deals")

    # ------------------------------------------------------------------ #
    #  customs_entries  (TRD-03, TRD-07, BR-21)
    # ------------------------------------------------------------------ #
    op.create_table(
        "customs_entries",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("entry_number", sa.String(50), nullable=False),
        sa.Column("deal_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("trade_deals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("entry_type", sa.String(20), nullable=False),  # IMPORT | EXPORT
        sa.Column("declared_quantity_mt", sa.Numeric(14, 4), nullable=False),
        sa.Column("declared_value", sa.Numeric(18, 4), nullable=True),
        sa.Column("currency", sa.String(10), nullable=False, server_default="USD"),
        sa.Column("duty_amount", sa.Numeric(18, 4), nullable=True),
        sa.Column("port_of_entry", sa.String(100), nullable=True),
        sa.Column("filing_date", sa.Date, nullable=True),
        sa.Column("clearance_date", sa.Date, nullable=True),
        sa.Column("status", sa.String(30), nullable=False, server_default="FILED"),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
        sa.UniqueConstraint("entry_number", "tenant_id", name="uq_customs_entry_number_tenant"),
        sa.CheckConstraint("entry_type IN ('IMPORT','EXPORT')", name="ck_customs_entry_type"),
        sa.CheckConstraint("status IN ('FILED','UNDER_EXAMINATION','CLEARED','HELD','REJECTED')", name="ck_customs_status"),
    )
    op.create_index("ix_customs_entries_tenant_id", "customs_entries", ["tenant_id"])
    op.create_index("ix_customs_entries_status", "customs_entries", ["status"])
    _apply_rls("customs_entries")

    # ------------------------------------------------------------------ #
    #  batch_genealogy_links  (TRC-01, TRC-02, TRC-03, TRC-04)
    # ------------------------------------------------------------------ #
    op.create_table(
        "batch_genealogy_links",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("batch_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("product_batches.id", ondelete="CASCADE"), nullable=False),
        # Upstream references (nullable — not all hops exist for every batch)
        sa.Column("cargo_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("crude_cargoes.id", ondelete="SET NULL"), nullable=True),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("refinery_runs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("loading_id", postgresql.UUID(as_uuid=True), nullable=True),   # FK to terminal_loadings (cross-domain ref)
        sa.Column("trip_id", postgresql.UUID(as_uuid=True), nullable=True),       # FK to tanker_trip_orders
        sa.Column("custody_id", postgresql.UUID(as_uuid=True), nullable=True),    # FK to custody_transfer_records
        # Blend metadata (TRC-04)
        sa.Column("blend_proportion_pct", sa.Numeric(7, 4), nullable=True),
        sa.Column("blend_confidence", sa.String(20), nullable=True),  # HIGH | MEDIUM | LOW
        # Hold/recall (TRC-03)
        sa.Column("is_on_hold", sa.Boolean, nullable=False, server_default="FALSE"),
        sa.Column("hold_reason", sa.Text, nullable=True),
        sa.Column("hold_raised_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("NOW()")),
    )
    op.create_index("ix_batch_genealogy_links_tenant_id", "batch_genealogy_links", ["tenant_id"])
    op.create_index("ix_batch_genealogy_links_batch_id", "batch_genealogy_links", ["batch_id"])
    op.create_index("ix_batch_genealogy_links_cargo_id", "batch_genealogy_links", ["cargo_id"])
    _apply_rls("batch_genealogy_links")


def downgrade() -> None:
    op.drop_table("batch_genealogy_links")
    op.drop_table("customs_entries")
    op.drop_table("trade_deals")
    op.drop_table("product_batches")
    op.drop_table("refinery_runs")
    op.drop_table("crude_cargoes")
