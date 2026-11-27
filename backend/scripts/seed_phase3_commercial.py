"""Idempotent Phase 3 Commercial Operations demo seeder."""

import asyncio
from datetime import date, timedelta
from decimal import Decimal
import sys
import uuid

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from sqlalchemy import select

from app.core.database import tenant_session
import app.domains.platform.models  # noqa: F401
from app.domains.master_data.models import Product
from app.domains.com.models import B2BAccount
from app.domains.com.services import CommercialService

DEMO_TENANT_ID = uuid.UUID("a0000000-0000-0000-0000-000000000001")
STATION_NODE_ID = uuid.UUID("b0000000-0000-0000-0000-000000000001")


async def seed_phase3():
    print("🌱 Seeding Phase 3 Commercial Operations demo data...\n")
    svc = CommercialService()

    async with tenant_session(DEMO_TENANT_ID) as session:
        hsd = (
            await session.execute(
                select(Product).where(Product.tenant_id == DEMO_TENANT_ID, Product.code == "HSD")
            )
        ).scalars().first()
        if not hsd:
            raise RuntimeError("HSD product not found for DEMO_TENANT_ID")
        hsd_product_id = hsd.id
        existing = (
            await session.execute(
                select(B2BAccount).where(
                    B2BAccount.tenant_id == DEMO_TENANT_ID,
                    B2BAccount.account_code == "CORP-APEX-FLEET",
                )
            )
        ).scalar_one_or_none()

        if existing:
            print("  ✓ Phase 3 B2B fleet demo data already seeded.")
            return

        acct = await svc.create_b2b_account(
            session=session,
            tenant_id=DEMO_TENANT_ID,
            account_code="CORP-APEX-FLEET",
            company_name="Apex Logistics & Haulage Pvt Ltd",
            tax_id="27AABCA9911K1Z5",
            credit_limit=Decimal("1500000.0000"),
            billing_cycle_days=30,
        )

        v1 = await svc.register_vehicle(
            session, DEMO_TENANT_ID, acct.id, "MH04JK4421", "HEAVY_TRUCK", ["HSD"], Decimal("8000.0000")
        )
        v2 = await svc.register_vehicle(
            session, DEMO_TENANT_ID, acct.id, "MH04JK8810", "TANKER", ["HSD"], Decimal("12000.0000")
        )

        c1 = await svc.issue_fuel_card(
            session, DEMO_TENANT_ID, acct.id, "7088-4410-0001", v1.id, Decimal("80000.0000")
        )
        c2 = await svc.issue_fuel_card(
            session, DEMO_TENANT_ID, acct.id, "7088-4410-0002", v2.id, Decimal("120000.0000")
        )

        await svc.create_bulk_contract(
            session=session,
            tenant_id=DEMO_TENANT_ID,
            account_id=acct.id,
            product_id=hsd_product_id,
            contract_number="BLK-APEX-2026-01",
            committed_volume_kl=Decimal("150.0000"),
            contracted_rate_per_litre=Decimal("87.5000"),
            valid_from=date.today() - timedelta(days=30),
            valid_to=date.today() + timedelta(days=335),
        )

        await svc.authorize_and_capture_dispense(
            session, DEMO_TENANT_ID, acct.id, STATION_NODE_ID, hsd_product_id,
            Decimal("420.0000"), Decimal("87.5000"), v1.id, c1.id
        )
        await svc.authorize_and_capture_dispense(
            session, DEMO_TENANT_ID, acct.id, STATION_NODE_ID, hsd_product_id,
            Decimal("680.0000"), Decimal("87.5000"), v2.id, c2.id
        )
        await svc.record_b2b_payment(
            session, DEMO_TENANT_ID, acct.id, Decimal("25000.0000"), "NEFT-HDFC-77123"
        )

        print("  ✓ Seeded B2B Account, 2 Fleet Vehicles, 2 Fuel Cards, 1 Bulk Contract, 2 Authorizations & Payment")

    print("\n✅ Phase 3 Commercial Operations demo data ready!")


if __name__ == "__main__":
    asyncio.run(seed_phase3())
