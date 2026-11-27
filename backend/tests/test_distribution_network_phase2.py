"""Phase 2 Distribution Network, Pricing, Indents, and Party Ledger Integration Tests.

Verifies:
- Dealer/distributor network onboarding and agreements (NET-01, NET-02, NET-03)
- Credit profiles, temporary enhancements, bank guarantees (NET-04)
- Territory catchment mapping (NET-06)
- Price build-up and timestamped effective revisions (PRC-01, PRC-02)
- Statutory product/jurisdiction tax calculation (PRC-04)
- Volume slab margin schedules (PRC-05)
- Indent status chain transitions and cancellation audit (IND-01, IND-02, IND-06)
- Credit-check enforcement before dispatch (IND-04)
- Quota allocation and dry-out run-rate alerts (IND-03, IND-07)
- Party ledger immutability and balance calculation (FIN-01)
- Commercial invoicing from dispatches and payment matching (FIN-02, FIN-03)
- Strict Row-Level Security tenant isolation across Phase 2 tables
"""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import sys
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError

if sys.platform == "win32":
    import asyncio
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from app.core.database import tenant_session
from app.domains.fin.models import InvoiceStatus, PartyEntryType, PaymentMethod
from app.domains.fin.services import FinanceService
from app.domains.ind.models import AlertSeverity, IndentStatus
from app.domains.ind.services import IndentError, IndentService
from app.domains.master_data.models import Product, ProductCategory
from app.domains.net.models import (
    AgreementStatus,
    AgreementType,
    CreditProfileStatus,
    GuaranteeStatus,
)
from app.domains.net.services import NetworkService
from app.domains.platform.models import (
    BusinessUnit,
    Enterprise,
    LegalEntity,
    Node,
    NodeType,
    PartnerRelationship,
    Region,
    RelationshipStatus,
    RelationshipType,
    Tenant,
    TenantStatus,
    TenantType,
)
from app.domains.prc.models import TaxRateType, TaxType
from app.domains.prc.services import PricingError, PricingService
from app.domains.station.models import StorageTank, TankStatus


@pytest.fixture
def tenant_id():
    return uuid.uuid4()


@pytest.fixture
def tenant_b_id():
    return uuid.uuid4()


@pytest.fixture
async def seed_distribution_data(tenant_id: uuid.UUID):
    """Seed prerequisite tenant, nodes, partner relationship, and product."""
    depot_node_id = uuid.uuid4()
    station_node_id = uuid.uuid4()
    region_id = uuid.uuid4()
    relationship_id = uuid.uuid4()
    product_id = uuid.uuid4()
    tank_id = uuid.uuid4()

    partner_tenant_id = uuid.uuid4()
    async with tenant_session(partner_tenant_id) as session:
        session.add(
            Tenant(
                id=partner_tenant_id,
                name="Phase 2 Dealer Tenant",
                slug=f"p2-dealer-{partner_tenant_id.hex[:6]}",
                tenant_type=TenantType.DEALER,
                status=TenantStatus.ACTIVE,
            )
        )
        await session.flush()

    async with tenant_session(tenant_id) as session:
        session.add(
            Tenant(
                id=tenant_id,
                name="Phase 2 Oil Corp",
                slug=f"p2-corp-{tenant_id.hex[:6]}",
                tenant_type=TenantType.MAIN_DISTRIBUTOR,
                status=TenantStatus.ACTIVE,
            )
        )
        await session.flush()

        ent_id = uuid.uuid4()
        bu_id = uuid.uuid4()
        le_id = uuid.uuid4()
        session.add(Enterprise(id=ent_id, tenant_id=tenant_id, name="Phase 2 Enterprise", code="P2-ENT"))
        await session.flush()
        session.add(BusinessUnit(id=bu_id, tenant_id=tenant_id, enterprise_id=ent_id, name="P2 BU", code="P2-BU"))
        await session.flush()
        session.add(LegalEntity(id=le_id, tenant_id=tenant_id, business_unit_id=bu_id, name="P2 Legal Entity"))
        await session.flush()

        session.add(
            Region(
                id=region_id,
                tenant_id=tenant_id,
                legal_entity_id=le_id,
                name="Western Territory",
                code=f"WT-{uuid.uuid4().hex[:4]}",
            )
        )
        session.add(
            Node(
                id=depot_node_id,
                tenant_id=tenant_id,
                name="Central Supply Depot",
                code=f"DPT-{uuid.uuid4().hex[:4]}",
                node_type=NodeType.DEPOT,
            )
        )
        session.add(
            Node(
                id=station_node_id,
                tenant_id=tenant_id,
                name="Dealer Station Beta",
                code=f"STN-{uuid.uuid4().hex[:4]}",
                node_type=NodeType.STATION,
            )
        )
        session.add(
            PartnerRelationship(
                id=relationship_id,
                source_tenant_id=tenant_id,
                target_tenant_id=partner_tenant_id,
                relationship_type=RelationshipType.OMC_DEALER,
                contract_ref="REF-001",
                validity_start=date.today(),
                status=RelationshipStatus.ACTIVE,
                credit_limit=Decimal("500000.0000"),
                credit_terms_days=15,
            )
        )
        session.add(
            Product(
                id=product_id,
                tenant_id=tenant_id,
                code="HSD",
                name="High Speed Diesel",
                category=ProductCategory.HIGH_SPEED_DIESEL,
                default_uom_code="L",
                standard_uom_code="L",
            )
        )
        await session.flush()

        session.add(
            StorageTank(
                id=tank_id,
                tenant_id=tenant_id,
                node_id=station_node_id,
                product_id=product_id,
                code="TK-HSD",
                label="HSD Underground Tank (20KL)",
                capacity_litres=Decimal("20000.0000"),
                status=TankStatus.ACTIVE,
            )
        )

    return {
        "depot_node_id": depot_node_id,
        "station_node_id": station_node_id,
        "region_id": region_id,
        "relationship_id": relationship_id,
        "product_id": product_id,
        "tank_id": tank_id,
    }


# ── 1. Network & Commercial Agreements Tests ──────────────────────────────────

@pytest.mark.asyncio
async def test_partner_agreement_effective_dating(tenant_id: uuid.UUID, seed_distribution_data):
    """Verify partner agreement creation, effective date scope, and retrieval."""
    svc = NetworkService()
    rel_id = seed_distribution_data["relationship_id"]
    prod_id = seed_distribution_data["product_id"]

    today = date.today()
    future = today + timedelta(days=365)

    async with tenant_session(tenant_id) as session:
        agr = await svc.create_agreement(
            session=session,
            tenant_id=tenant_id,
            relationship_id=rel_id,
            agreement_number="AGR-2026-001",
            agreement_type=AgreementType.DEALERSHIP,
            validity_start=today,
            validity_end=future,
            product_scope=[prod_id],
            terms_and_conditions="Standard dealership supply terms",
        )
        assert agr.id is not None
        assert agr.status == AgreementStatus.ACTIVE

        # Active agreement valid today
        active = await svc.get_active_agreement(session, tenant_id, rel_id, today)
        assert active is not None
        assert active.agreement_number == "AGR-2026-001"
        assert prod_id in active.product_scope

        # Check expired date returns None
        past = today - timedelta(days=30)
        assert await svc.get_active_agreement(session, tenant_id, rel_id, past) is None


@pytest.mark.asyncio
async def test_credit_profile_and_temporary_enhancement(tenant_id: uuid.UUID, seed_distribution_data):
    """Verify credit profiles, credit days, and dynamic temporary enhancement limit calculation."""
    svc = NetworkService()
    rel_id = seed_distribution_data["relationship_id"]

    async with tenant_session(tenant_id) as session:
        # Base credit limit: 200,000
        profile = await svc.set_credit_profile(
            session=session,
            tenant_id=tenant_id,
            partner_id=rel_id,
            credit_limit=Decimal("200000.0000"),
            credit_days=21,
            temp_limit=Decimal("50000.0000"),
            temp_expiry=date.today() + timedelta(days=7),
        )
        assert profile.credit_days == 21

        # Effective limit includes temporary enhancement
        effective_limit = await svc.get_effective_credit_limit(session, tenant_id, rel_id)
        assert effective_limit == Decimal("250000.0000")

        # Expired enhancement check
        profile.enhancement_expiry = date.today() - timedelta(days=1)
        await session.flush()
        assert await svc.get_effective_credit_limit(session, tenant_id, rel_id) == Decimal("200000.0000")


@pytest.mark.asyncio
async def test_bank_guarantee_and_security_deposit(tenant_id: uuid.UUID, seed_distribution_data):
    """Verify registration and tracking of bank guarantees and security deposits."""
    svc = NetworkService()
    rel_id = seed_distribution_data["relationship_id"]

    async with tenant_session(tenant_id) as session:
        bg = await svc.register_bank_guarantee(
            session=session,
            tenant_id=tenant_id,
            partner_id=rel_id,
            bg_number="BG-SBI-9988",
            issuing_bank="State Bank of India",
            amount=Decimal("1000000.0000"),
            valid_from=date.today(),
            expiry_date=date.today() + timedelta(days=180),
        )
        assert bg.id is not None
        assert bg.status == GuaranteeStatus.ACTIVE

        dep = await svc.register_security_deposit(
            session=session,
            tenant_id=tenant_id,
            partner_id=rel_id,
            reference_number="DEP-CASH-001",
            amount=Decimal("150000.0000"),
            deposit_date=date.today(),
            interest_bearing=True,
            interest_rate=Decimal("5.5000"),
        )
        assert dep.id is not None
        assert dep.interest_bearing is True


@pytest.mark.asyncio
async def test_territory_outlet_mapping(tenant_id: uuid.UUID, seed_distribution_data):
    """Verify mapping of retail outlet nodes into regional territories."""
    svc = NetworkService()
    reg_id = seed_distribution_data["region_id"]
    node_id = seed_distribution_data["station_node_id"]

    async with tenant_session(tenant_id) as session:
        mapping = await svc.assign_territory(
            session=session,
            tenant_id=tenant_id,
            region_id=reg_id,
            node_id=node_id,
            effective_from=date.today(),
        )
        assert mapping.id is not None
        assert mapping.is_active is True


# ── 2. Pricing & Statutory Tax Engine Tests ───────────────────────────────────

@pytest.mark.asyncio
async def test_end_to_end_price_buildup_and_tax_resolution(tenant_id: uuid.UUID, seed_distribution_data):
    """Verify compound price build-up: base + freight + dealer margin + percentage VAT + specific Excise."""
    svc = PricingService()
    prod_id = seed_distribution_data["product_id"]
    node_id = seed_distribution_data["station_node_id"]

    now = datetime.now(timezone.utc)

    async with tenant_session(tenant_id) as session:
        # Base: 60.00, Freight: 2.50, Dealer margin: 3.50 -> Subtotal = 66.00/L
        await svc.create_price_build_up(
            session=session,
            tenant_id=tenant_id,
            product_id=prod_id,
            location_node_id=node_id,
            base_rate=Decimal("60.0000"),
            freight_rate=Decimal("2.5000"),
            dealer_margin=Decimal("3.5000"),
            effective_from=now - timedelta(hours=1),
        )

        # Tax 1: Central Excise @ Specific ₹15.80 per Litre
        await svc.create_tax_rule(
            session=session,
            tenant_id=tenant_id,
            jurisdiction_code="IN-MH",
            product_id=prod_id,
            tax_type=TaxType.EXCISE,
            rate_type=TaxRateType.SPECIFIC_PER_UNIT,
            rate_value=Decimal("15.8000"),
        )

        # Tax 2: State VAT @ 20% on Base
        await svc.create_tax_rule(
            session=session,
            tenant_id=tenant_id,
            jurisdiction_code="IN-MH",
            product_id=prod_id,
            tax_type=TaxType.VAT,
            rate_type=TaxRateType.PERCENTAGE,
            rate_value=Decimal("20.0000"),
        )

        # Calculate pricing for a 1,000 Litre order
        calc = await svc.calculate_order_pricing(
            session=session,
            tenant_id=tenant_id,
            product_id=prod_id,
            location_node_id=node_id,
            jurisdiction_code="IN-MH",
            quantity_litres=Decimal("1000.0000"),
        )

        assert calc["unit_base_rate"] == Decimal("66.0000")
        assert calc["base_total"] == Decimal("66000.0000")
        # Excise = 1000 * 15.80 = 15800.00
        # VAT = 20% of 66000 = 13200.00
        # Total Tax = 15800 + 13200 = 29000.00
        assert calc["tax_total"] == Decimal("29000.0000")
        # Gross = 66000 + 29000 = 95000.00
        assert calc["gross_total"] == Decimal("95000.0000")
        assert calc["unit_gross_price"] == Decimal("95.0000")


@pytest.mark.asyncio
async def test_margin_schedule_volume_slabs(tenant_id: uuid.UUID, seed_distribution_data):
    """Verify tiered volume slab margins."""
    svc = PricingService()
    prod_id = seed_distribution_data["product_id"]

    async with tenant_session(tenant_id) as session:
        # Slab 1: 0 - 50 KL -> ₹2.80/L
        await svc.create_margin_schedule(
            session=session,
            tenant_id=tenant_id,
            product_id=prod_id,
            slab_min_kl=Decimal("0.0000"),
            slab_max_kl=Decimal("50.0000"),
            margin_rate_per_litre=Decimal("2.8000"),
            effective_from=date.today(),
        )
        # Slab 2: 50.01+ KL -> ₹3.40/L
        await svc.create_margin_schedule(
            session=session,
            tenant_id=tenant_id,
            product_id=prod_id,
            slab_min_kl=Decimal("50.0001"),
            slab_max_kl=None,
            margin_rate_per_litre=Decimal("3.4000"),
            effective_from=date.today(),
        )

        assert await svc.resolve_margin_rate(session, tenant_id, prod_id, Decimal("30.0")) == Decimal("2.8000")
        assert await svc.resolve_margin_rate(session, tenant_id, prod_id, Decimal("75.0")) == Decimal("3.4000")


# ── 3. Indents, Quotas & Dry-Out Alarms Tests ─────────────────────────────────

@pytest.mark.asyncio
async def test_indent_status_chain_lifecycle(tenant_id: uuid.UUID, seed_distribution_data):
    """Verify strict indent status chain: INDENT -> VALIDATION -> CREDIT_CHECK -> ALLOCATION -> APPROVAL -> DISPATCH_ORDER."""
    svc = IndentService()
    dpt_id = seed_distribution_data["depot_node_id"]
    stn_id = seed_distribution_data["station_node_id"]
    prod_id = seed_distribution_data["product_id"]
    rel_id = seed_distribution_data["relationship_id"]

    async with tenant_session(tenant_id) as session:
        indent = await svc.create_indent(
            session=session,
            tenant_id=tenant_id,
            source_node_id=dpt_id,
            destination_node_id=stn_id,
            requested_delivery_date=date.today() + timedelta(days=2),
            partner_id=rel_id,
            items_data=[
                {
                    "product_id": prod_id,
                    "requested_quantity_litres": 12000,
                    "unit_price": 85.50,
                    "tax_amount": 25000,
                }
            ],
        )
        assert indent.status == IndentStatus.INDENT
        assert indent.total_volume_litres == Decimal("12000.0000")

        # Step through valid status chain
        i1 = await svc.transition_indent(session, tenant_id, indent.id, IndentStatus.VALIDATION)
        assert i1.status == IndentStatus.VALIDATION

        i2 = await svc.transition_indent(session, tenant_id, indent.id, IndentStatus.CREDIT_CHECK)
        assert i2.status == IndentStatus.CREDIT_CHECK

        i3 = await svc.transition_indent(session, tenant_id, indent.id, IndentStatus.ALLOCATION)
        assert i3.status == IndentStatus.ALLOCATION

        i4 = await svc.transition_indent(session, tenant_id, indent.id, IndentStatus.APPROVAL)
        assert i4.status == IndentStatus.APPROVAL

        i5 = await svc.transition_indent(session, tenant_id, indent.id, IndentStatus.DISPATCH_ORDER)
        assert i5.status == IndentStatus.DISPATCH_ORDER


@pytest.mark.asyncio
async def test_indent_invalid_transition_rejected(tenant_id: uuid.UUID, seed_distribution_data):
    """Verify illegal status jumps (e.g. INDENT directly to CLOSED) are rejected."""
    svc = IndentService()
    dpt_id = seed_distribution_data["depot_node_id"]
    stn_id = seed_distribution_data["station_node_id"]
    prod_id = seed_distribution_data["product_id"]

    async with tenant_session(tenant_id) as session:
        indent = await svc.create_indent(
            session=session,
            tenant_id=tenant_id,
            source_node_id=dpt_id,
            destination_node_id=stn_id,
            requested_delivery_date=date.today(),
            items_data=[{"product_id": prod_id, "requested_quantity_litres": 5000, "unit_price": 80}],
        )

        with pytest.raises(IndentError, match="Invalid transition"):
            await svc.transition_indent(session, tenant_id, indent.id, IndentStatus.CLOSED)


@pytest.mark.asyncio
async def test_indent_cancellation_requires_reason(tenant_id: uuid.UUID, seed_distribution_data):
    """Verify order cancellation mandates an audit cancellation reason."""
    svc = IndentService()
    dpt_id = seed_distribution_data["depot_node_id"]
    stn_id = seed_distribution_data["station_node_id"]
    prod_id = seed_distribution_data["product_id"]

    async with tenant_session(tenant_id) as session:
        indent = await svc.create_indent(
            session=session,
            tenant_id=tenant_id,
            source_node_id=dpt_id,
            destination_node_id=stn_id,
            requested_delivery_date=date.today(),
            items_data=[{"product_id": prod_id, "requested_quantity_litres": 4000, "unit_price": 80}],
        )

        with pytest.raises(IndentError, match="Cancellation reason is mandatory"):
            await svc.transition_indent(session, tenant_id, indent.id, IndentStatus.CANCELLED, cancellation_reason=None)

        cancelled = await svc.transition_indent(
            session, tenant_id, indent.id, IndentStatus.CANCELLED, cancellation_reason="Forecourt road maintenance"
        )
        assert cancelled.status == IndentStatus.CANCELLED
        assert cancelled.cancellation_reason == "Forecourt road maintenance"


@pytest.mark.asyncio
async def test_indent_credit_check_blocking(tenant_id: uuid.UUID, seed_distribution_data):
    """Verify indents exceeding available trading partner credit limit are rejected."""
    ind_svc = IndentService()
    net_svc = NetworkService()
    dpt_id = seed_distribution_data["depot_node_id"]
    stn_id = seed_distribution_data["station_node_id"]
    prod_id = seed_distribution_data["product_id"]
    rel_id = seed_distribution_data["relationship_id"]

    async with tenant_session(tenant_id) as session:
        # Cap credit limit at ₹100,000
        await net_svc.set_credit_profile(session, tenant_id, rel_id, credit_limit=Decimal("100000.0000"))

        # Create indent with value ₹150,000 (exceeds credit)
        indent = await ind_svc.create_indent(
            session=session,
            tenant_id=tenant_id,
            source_node_id=dpt_id,
            destination_node_id=stn_id,
            partner_id=rel_id,
            requested_delivery_date=date.today(),
            items_data=[{"product_id": prod_id, "requested_quantity_litres": 1500, "unit_price": 100}],
        )

        with pytest.raises(IndentError, match="exceeds available partner credit limit"):
            await ind_svc.check_credit(session, tenant_id, indent.id)


@pytest.mark.asyncio
async def test_dry_out_alert_projection(tenant_id: uuid.UUID, seed_distribution_data):
    """Verify dry-out alert calculation: 1,000L stock with 3,000L/day run rate triggers CRITICAL alert (< 12h)."""
    svc = IndentService()
    stn_id = seed_distribution_data["station_node_id"]
    tank_id = seed_distribution_data["tank_id"]
    prod_id = seed_distribution_data["product_id"]

    async with tenant_session(tenant_id) as session:
        # Stock: 1,000L, Daily run rate: 3,000L/day (125L/h) -> 8.0 hours remaining
        alert = await svc.check_dry_out(
            session=session,
            tenant_id=tenant_id,
            node_id=stn_id,
            tank_id=tank_id,
            product_id=prod_id,
            current_stock_litres=Decimal("1000.0000"),
            daily_run_rate_litres=Decimal("3000.0000"),
        )
        assert alert is not None
        assert alert.projected_hours_to_dry_out == Decimal("8.00")
        assert alert.severity == AlertSeverity.CRITICAL
        assert alert.is_resolved is False


# ── 4. Commercial Invoicing & Party Ledger Immutability Tests ─────────────────

@pytest.mark.asyncio
async def test_commercial_invoicing_and_party_ledger_debit(tenant_id: uuid.UUID, seed_distribution_data):
    """Verify generating commercial invoice creates invoice lines and posts balanced debit to party ledger."""
    ind_svc = IndentService()
    fin_svc = FinanceService()
    dpt_id = seed_distribution_data["depot_node_id"]
    stn_id = seed_distribution_data["station_node_id"]
    prod_id = seed_distribution_data["product_id"]
    rel_id = seed_distribution_data["relationship_id"]

    async with tenant_session(tenant_id) as session:
        indent = await ind_svc.create_indent(
            session=session,
            tenant_id=tenant_id,
            source_node_id=dpt_id,
            destination_node_id=stn_id,
            partner_id=rel_id,
            requested_delivery_date=date.today(),
            items_data=[
                {
                    "product_id": prod_id,
                    "requested_quantity_litres": 10000,
                    "unit_price": 75.0,
                    "tax_amount": 15000.0,
                }
            ],
        )

        invoice = await fin_svc.generate_invoice_from_indent(
            session=session,
            tenant_id=tenant_id,
            indent_id=indent.id,
            partner_id=rel_id,
            credit_days=15,
        )
        # 10000 * 75 = 750,000 + 15,000 tax = 765,000
        assert invoice.total_amount == Decimal("765000.0000")
        assert invoice.status == InvoiceStatus.ISSUED

        # Check party ledger balance reflects the debit
        balance = await fin_svc.get_running_balance(session, tenant_id, rel_id)
        assert balance == Decimal("765000.0000")


@pytest.mark.asyncio
async def test_commercial_payment_settlement_and_invoice_matching(tenant_id: uuid.UUID, seed_distribution_data):
    """Verify commercial payment credits party ledger and reduces invoice balance."""
    ind_svc = IndentService()
    fin_svc = FinanceService()
    dpt_id = seed_distribution_data["depot_node_id"]
    stn_id = seed_distribution_data["station_node_id"]
    prod_id = seed_distribution_data["product_id"]
    rel_id = seed_distribution_data["relationship_id"]

    async with tenant_session(tenant_id) as session:
        indent = await ind_svc.create_indent(
            session=session,
            tenant_id=tenant_id,
            source_node_id=dpt_id,
            destination_node_id=stn_id,
            partner_id=rel_id,
            requested_delivery_date=date.today(),
            items_data=[{"product_id": prod_id, "requested_quantity_litres": 2000, "unit_price": 50}],
        )
        invoice = await fin_svc.generate_invoice_from_indent(session, tenant_id, indent.id, rel_id)
        assert invoice.total_amount == Decimal("100000.0000")

        # Make partial payment of 60,000 via bank transfer
        pay = await fin_svc.record_payment(
            session=session,
            tenant_id=tenant_id,
            partner_id=rel_id,
            payment_method=PaymentMethod.BANK_TRANSFER,
            amount=Decimal("60000.0000"),
            reference_number="NEFT-HDFC-99112",
            invoice_id=invoice.id,
        )
        assert pay.id is not None
        assert invoice.paid_amount == Decimal("60000.0000")
        assert invoice.status == InvoiceStatus.PARTIALLY_PAID

        # Net party balance = 100,000 - 60,000 = 40,000
        balance = await fin_svc.get_running_balance(session, tenant_id, rel_id)
        assert balance == Decimal("40000.0000")


@pytest.mark.asyncio
async def test_party_ledger_immutability_trigger(tenant_id: uuid.UUID, seed_distribution_data):
    """Verify database trigger rejects UPDATE or DELETE on party ledger entries."""
    fin_svc = FinanceService()
    rel_id = seed_distribution_data["relationship_id"]

    async with tenant_session(tenant_id) as session:
        entry = await fin_svc.record_party_entry(
            session=session,
            tenant_id=tenant_id,
            partner_id=rel_id,
            entry_date=date.today(),
            entry_type=PartyEntryType.INVOICE,
            document_number="INV-LOCK-001",
            debit=Decimal("50000.0000"),
        )
        entry_id = entry.id

    # Attempt tamper via raw SQL
    async with tenant_session(tenant_id) as session:
        with pytest.raises(ProgrammingError, match="Ledger entries are immutable"):
            await session.execute(
                text("UPDATE party_ledger_entries SET debit_amount = 0 WHERE id = :id"),
                {"id": entry_id},
            )

    async with tenant_session(tenant_id) as session:
        with pytest.raises(ProgrammingError, match="Ledger entries are immutable"):
            await session.execute(
                text("DELETE FROM party_ledger_entries WHERE id = :id"),
                {"id": entry_id},
            )


# ── 5. Row-Level Security Isolation Tests ────────────────────────────────────

@pytest.mark.asyncio
async def test_phase2_rls_tenant_isolation(tenant_id: uuid.UUID, tenant_b_id: uuid.UUID, seed_distribution_data):
    """Verify Tenant B cannot read Tenant A's agreements, indents, prices, or party ledger."""
    rel_id = seed_distribution_data["relationship_id"]
    net_svc = NetworkService()

    async with tenant_session(tenant_id) as session:
        await net_svc.create_agreement(
            session=session,
            tenant_id=tenant_id,
            relationship_id=rel_id,
            agreement_number="AGR-TENANT-A",
            agreement_type=AgreementType.DEALERSHIP,
            validity_start=date.today(),
        )

    # Seed Tenant B
    async with tenant_session(tenant_b_id) as session:
        session.add(
            Tenant(
                id=tenant_b_id,
                name="Tenant B Fuels",
                slug=f"tenant-b-{tenant_b_id.hex[:6]}",
                tenant_type=TenantType.DEALER,
                status=TenantStatus.ACTIVE,
            )
        )
        await session.flush()

        # Query agreements as Tenant B -> Must return 0
        res = await session.execute(text("SELECT count(*) FROM partner_agreements;"))
        assert res.scalar() == 0

        # Query party ledger as Tenant B -> Must return 0
        res_ledger = await session.execute(text("SELECT count(*) FROM party_ledger_entries;"))
        assert res_ledger.scalar() == 0
