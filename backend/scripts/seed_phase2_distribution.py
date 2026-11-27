"""Idempotent Phase 2 Distribution Network demo data seeder."""

import asyncio
from datetime import date, timedelta
from decimal import Decimal
import sys
import uuid

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from sqlalchemy import select

from app.core.database import tenant_session
import app.domains.workflow.models  # noqa: F401
from app.domains.fin.models import CommercialInvoice, PartyEntryType, PaymentMethod
from app.domains.fin.services import FinanceService
from app.domains.ind.models import IndentHeader, IndentStatus
from app.domains.ind.services import IndentService
from app.domains.master_data.models import Product, ProductCategory
from app.domains.net.models import AgreementType, PartnerAgreement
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
from app.domains.prc.models import PriceBuildUp, TaxRateType, TaxType
from app.domains.prc.services import PricingService

DEMO_TENANT_ID = uuid.UUID("a0000000-0000-0000-0000-000000000001")
DEALER_TENANT_ID = uuid.UUID("a0000000-0000-0000-0000-000000000002")
DEPOT_NODE_ID = uuid.UUID("b0000000-0000-0000-0000-000000000002")
STATION_NODE_ID = uuid.UUID("b0000000-0000-0000-0000-000000000001")
REL_ID = uuid.UUID("c0000000-0000-0000-0000-000000000001")
HSD_PRODUCT_ID = uuid.UUID("d0000000-0000-0000-0000-000000000001")
MS_PRODUCT_ID = uuid.UUID("d0000000-0000-0000-0000-000000000002")

async def seed_phase2():
    print("🌱 Seeding Phase 2 Distribution Network demo data...\n")

    async with tenant_session(DEALER_TENANT_ID) as session:
        t_dealer = (await session.execute(select(Tenant).where(Tenant.id == DEALER_TENANT_ID))).scalar_one_or_none()
        if not t_dealer:
            t_dealer = Tenant(
                id=DEALER_TENANT_ID,
                name="Western Highway Fuels (Dealer)",
                slug="western-highway-dealer",
                tenant_type=TenantType.DEALER,
                status=TenantStatus.ACTIVE,
            )
            session.add(t_dealer)
            await session.flush()

    async with tenant_session(DEMO_TENANT_ID) as session:
        if True:
            # 1. Ensure Demo Tenant exists
            t_main = (await session.execute(select(Tenant).where(Tenant.id == DEMO_TENANT_ID))).scalar_one_or_none()
            if not t_main:
                t_main = Tenant(
                    id=DEMO_TENANT_ID,
                    name="Apex Petroleum Corp",
                    slug="apex-petroleum",
                    tenant_type=TenantType.OMC,
                    status=TenantStatus.ACTIVE,
                )
                session.add(t_main)
                await session.flush()

            # 2. Ensure Region & Depot Node exist
            region = (await session.execute(select(Region).where(Region.tenant_id == DEMO_TENANT_ID))).scalars().first()
            if not region:
                ent = Enterprise(tenant_id=DEMO_TENANT_ID, name="Apex Energy Holdings", code="APEX-ENT")
                session.add(ent)
                await session.flush()
                bu = BusinessUnit(tenant_id=DEMO_TENANT_ID, enterprise_id=ent.id, name="Downstream Marketing", code="APEX-DM")
                session.add(bu)
                await session.flush()
                le = LegalEntity(tenant_id=DEMO_TENANT_ID, business_unit_id=bu.id, name="Apex Fuels India Ltd")
                session.add(le)
                await session.flush()
                region = Region(tenant_id=DEMO_TENANT_ID, legal_entity_id=le.id, name="Maharashtra West", code="IN-MH-W")
                session.add(region)
                await session.flush()

            depot = (await session.execute(select(Node).where(Node.id == DEPOT_NODE_ID))).scalar_one_or_none()
            if not depot:
                depot = Node(
                    id=DEPOT_NODE_ID,
                    tenant_id=DEMO_TENANT_ID,
                    region_id=region.id,
                    name="JNPT Coastal Terminal",
                    code="TERM-JNPT-01",
                    node_type=NodeType.DEPOT,
                )
                session.add(depot)
                await session.flush()

            station = (await session.execute(select(Node).where(Node.id == STATION_NODE_ID))).scalar_one_or_none()
            if not station:
                station = Node(
                    id=STATION_NODE_ID,
                    tenant_id=DEMO_TENANT_ID,
                    region_id=region.id,
                    name="Apex Central Station (RO-001)",
                    code="RO-001",
                    node_type=NodeType.STATION,
                )
                session.add(station)
                await session.flush()

            # 3. Ensure Products exist
            hsd = (await session.execute(select(Product).where(Product.id == HSD_PRODUCT_ID))).scalar_one_or_none()
            if not hsd:
                hsd = (await session.execute(select(Product).where(Product.tenant_id == DEMO_TENANT_ID, Product.code == "HSD"))).scalar_one_or_none()
                if not hsd:
                    hsd = Product(
                        id=HSD_PRODUCT_ID,
                        tenant_id=DEMO_TENANT_ID,
                        code="HSD",
                        name="High Speed Diesel (BS-VI)",
                        category=ProductCategory.HIGH_SPEED_DIESEL,
                        default_uom_code="L",
                        standard_uom_code="L",
                    )
                    session.add(hsd)
                    await session.flush()

            ms = (await session.execute(select(Product).where(Product.id == MS_PRODUCT_ID))).scalar_one_or_none()
            if not ms:
                ms = (await session.execute(select(Product).where(Product.tenant_id == DEMO_TENANT_ID, Product.code == "MS"))).scalar_one_or_none()
                if not ms:
                    ms = Product(
                        id=MS_PRODUCT_ID,
                        tenant_id=DEMO_TENANT_ID,
                        code="MS",
                        name="Motor Spirit Petrol (BS-VI)",
                        category=ProductCategory.MOTOR_SPIRIT,
                        default_uom_code="L",
                        standard_uom_code="L",
                    )
                    session.add(ms)
                    await session.flush()

            # 4. Partner Relationship
            rel = (await session.execute(select(PartnerRelationship).where(PartnerRelationship.id == REL_ID))).scalar_one_or_none()
            if not rel:
                rel = PartnerRelationship(
                    id=REL_ID,
                    source_tenant_id=DEMO_TENANT_ID,
                    target_tenant_id=DEALER_TENANT_ID,
                    relationship_type=RelationshipType.OMC_DEALER,
                    contract_ref="APEX-DLR-2026-001",
                    validity_start=date.today() - timedelta(days=90),
                    status=RelationshipStatus.ACTIVE,
                    credit_limit=Decimal("5000000.0000"),
                    credit_terms_days=15,
                )
                session.add(rel)
                await session.flush()

            # 5. Partner Agreement, Credit Profile & Bank Guarantee
            net_svc = NetworkService()
            existing_agr = (
                await session.execute(
                    select(PartnerAgreement).where(
                        PartnerAgreement.tenant_id == DEMO_TENANT_ID,
                        PartnerAgreement.agreement_number == "AGR-APEX-2026-01",
                    )
                )
            ).scalar_one_or_none()

            if not existing_agr:
                await net_svc.create_agreement(
                    session=session,
                    tenant_id=DEMO_TENANT_ID,
                    relationship_id=rel.id,
                    agreement_number="AGR-APEX-2026-01",
                    agreement_type=AgreementType.DEALERSHIP,
                    validity_start=date.today() - timedelta(days=90),
                    validity_end=date.today() + timedelta(days=365 * 3),
                    terms_and_conditions="Standard OMC-to-Dealer RO supply SLA. Minimum uplift 120 KL/month.",
                )
                await net_svc.set_credit_profile(
                    session=session,
                    tenant_id=DEMO_TENANT_ID,
                    partner_id=rel.id,
                    credit_limit=Decimal("5000000.0000"),
                    credit_days=15,
                    temp_limit=Decimal("1000000.0000"),
                    temp_expiry=date.today() + timedelta(days=30),
                )
                await net_svc.register_bank_guarantee(
                    session=session,
                    tenant_id=DEMO_TENANT_ID,
                    partner_id=rel.id,
                    bg_number="BG-HDFC-884210",
                    issuing_bank="HDFC Bank Ltd - Mumbai Fort",
                    amount=Decimal("2500000.0000"),
                    valid_from=date.today() - timedelta(days=60),
                    expiry_date=date.today() + timedelta(days=300),
                )
                print("  ✓ Seeded Partner Agreement, Credit Profile, and Bank Guarantee")

            # 6. Price Build-Up & Tax Rules
            prc_svc = PricingService()
            existing_pb = (
                await session.execute(
                    select(PriceBuildUp).where(
                        PriceBuildUp.tenant_id == DEMO_TENANT_ID,
                        PriceBuildUp.product_id == hsd.id,
                    )
                )
            ).scalars().first()

            if not existing_pb:
                await prc_svc.create_price_build_up(
                    session=session,
                    tenant_id=DEMO_TENANT_ID,
                    product_id=hsd.id,
                    location_node_id=depot.id,
                    base_rate=Decimal("61.2000"),
                    freight_rate=Decimal("2.4000"),
                    dealer_margin=Decimal("3.1000"),
                )
                await prc_svc.create_price_build_up(
                    session=session,
                    tenant_id=DEMO_TENANT_ID,
                    product_id=ms.id,
                    location_node_id=depot.id,
                    base_rate=Decimal("65.5000"),
                    freight_rate=Decimal("2.6000"),
                    dealer_margin=Decimal("3.8000"),
                )
                await prc_svc.create_tax_rule(
                    session=session,
                    tenant_id=DEMO_TENANT_ID,
                    jurisdiction_code="IN-MH",
                    product_id=hsd.id,
                    tax_type=TaxType.EXCISE,
                    rate_type=TaxRateType.SPECIFIC_PER_UNIT,
                    rate_value=Decimal("15.8000"),
                )
                await prc_svc.create_tax_rule(
                    session=session,
                    tenant_id=DEMO_TENANT_ID,
                    jurisdiction_code="IN-MH",
                    product_id=hsd.id,
                    tax_type=TaxType.VAT,
                    rate_type=TaxRateType.PERCENTAGE,
                    rate_value=Decimal("18.5000"),
                )
                await prc_svc.create_margin_schedule(
                    session=session,
                    tenant_id=DEMO_TENANT_ID,
                    product_id=hsd.id,
                    slab_min_kl=Decimal("0.0000"),
                    slab_max_kl=Decimal("100.0000"),
                    margin_rate_per_litre=Decimal("3.1000"),
                    effective_from=date.today() - timedelta(days=30),
                )
                print("  ✓ Seeded Price Build-Ups, Tax Rules, and Margin Schedules")

            # 7. Supply Indents & Commercial Invoicing / Ledger
            ind_svc = IndentService()
            fin_svc = FinanceService()
            existing_ind = (
                await session.execute(select(IndentHeader).where(IndentHeader.tenant_id == DEMO_TENANT_ID))
            ).scalars().first()

            if not existing_ind:
                ind1 = await ind_svc.create_indent(
                    session=session,
                    tenant_id=DEMO_TENANT_ID,
                    source_node_id=depot.id,
                    destination_node_id=station.id,
                    partner_id=rel.id,
                    requested_delivery_date=date.today(),
                    items_data=[
                        {
                            "product_id": hsd.id,
                            "requested_quantity_litres": 20000,
                            "unit_price": 84.50,
                            "tax_amount": 32000,
                        }
                    ],
                )
                for st in [IndentStatus.VALIDATION, IndentStatus.CREDIT_CHECK, IndentStatus.ALLOCATION, IndentStatus.APPROVAL, IndentStatus.DISPATCH_ORDER]:
                    await ind_svc.transition_indent(session, DEMO_TENANT_ID, ind1.id, st)

                inv1 = await fin_svc.generate_invoice_from_indent(
                    session=session,
                    tenant_id=DEMO_TENANT_ID,
                    indent_id=ind1.id,
                    partner_id=rel.id,
                    credit_days=15,
                )
                await fin_svc.record_payment(
                    session=session,
                    tenant_id=DEMO_TENANT_ID,
                    partner_id=rel.id,
                    payment_method=PaymentMethod.BANK_TRANSFER,
                    amount=Decimal("1000000.0000"),
                    reference_number="RTGS-HDFC-20261125",
                    invoice_id=inv1.id,
                )

                ind2 = await ind_svc.create_indent(
                    session=session,
                    tenant_id=DEMO_TENANT_ID,
                    source_node_id=depot.id,
                    destination_node_id=station.id,
                    partner_id=rel.id,
                    requested_delivery_date=date.today() + timedelta(days=1),
                    items_data=[
                        {
                            "product_id": ms.id,
                            "requested_quantity_litres": 12000,
                            "unit_price": 95.40,
                            "tax_amount": 28000,
                        }
                    ],
                )
                await ind_svc.transition_indent(session, DEMO_TENANT_ID, ind2.id, IndentStatus.VALIDATION)
                await ind_svc.transition_indent(session, DEMO_TENANT_ID, ind2.id, IndentStatus.CREDIT_CHECK)

                await ind_svc.create_indent(
                    session=session,
                    tenant_id=DEMO_TENANT_ID,
                    source_node_id=depot.id,
                    destination_node_id=station.id,
                    partner_id=rel.id,
                    requested_delivery_date=date.today() + timedelta(days=2),
                    items_data=[
                        {
                            "product_id": hsd.id,
                            "requested_quantity_litres": 16000,
                            "unit_price": 84.50,
                            "tax_amount": 25000,
                        }
                    ],
                )
                print("  ✓ Seeded 3 Indents, Commercial Invoice, and Party Ledger entries")

    print("\n✅ Phase 2 Distribution Network demo data ready!")


if __name__ == "__main__":
    asyncio.run(seed_phase2())
