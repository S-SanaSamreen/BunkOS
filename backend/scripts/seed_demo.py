"""Seed script: creates a demo user and station dataset for BunkOS login testing.

Platform-level tables (tenants, users, roles, permissions, role_assignments, sessions)
are written via bunkos_migrator (BYPASSRLS) because RLS guards those tables.

Tenant-scoped station data (nodes, products, tanks, dispensers, shifts …) is written
via tenant_session which sets the transaction-local tenant context.
"""

import asyncio
import sys
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import uuid

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.database import async_session_factory, migrator_engine, tenant_session
from app.core.security import hash_password
from app.domains.platform.models import (
    Tenant, TenantType, TenantStatus,
    Node, NodeType,
    User, Role, Permission, RolePermission, RoleAssignment,
)
from app.domains.master_data.models import (
    Product, ProductCategory, ProductGrade,
)
# Import all domain models so SQLAlchemy's mapper graph is complete
import app.domains.workflow.models  # noqa: F401 — registers workflow_instances table
import app.domains.audit.models     # noqa: F401
import app.domains.ledgers.models   # noqa: F401
from app.domains.station.models import (
    Dispenser, DispenserStatus,
    Nozzle, NozzleStatus,
    StorageTank, TankStatus,
    StationPrice,
    Shift, ShiftStatus,
    MeterReading, ReadingType,
    ComplianceItem,
)

# ── Fixed IDs so the script is idempotent ─────────────────────────────────────
DEMO_TENANT_ID = uuid.UUID("a0000000-0000-0000-0000-000000000001")
DEMO_NODE_ID   = uuid.UUID("b0000000-0000-0000-0000-000000000001")
DEMO_USER_ID   = uuid.UUID("d0000000-0000-0000-0000-000000000001")
DEMO_ROLE_ID   = uuid.UUID("c0000000-0000-0000-0000-000000000001")

DEMO_EMAIL    = "admin@bunkos.demo"
DEMO_PASSWORD = "Password123!"

PERMISSIONS = [
    ("station:read",             "View Station Operations",     "station"),
    ("station:shift:enter",      "Enter Shift and Readings",    "station"),
    ("station:asset:manage",     "Manage Dispensers and Tanks", "station"),
    ("station:credit:manage",    "Manage Station Credit",       "station"),
    ("station:compliance:manage","Manage Station Compliance",   "station"),
    ("station:audit:conduct",    "Conduct Station Audits",      "station"),
    ("platform:admin",           "Platform Administrator",      "platform"),
]


# Session factory that uses the migrator engine (BYPASSRLS)
migrator_session_factory = async_sessionmaker(
    bind=migrator_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


async def seed():
    print("🌱  Seeding BunkOS Demo Environment …\n")

    # ── 1. Platform objects via migrator (BYPASSRLS) ───────────────────────────
    async with migrator_session_factory() as session:
        async with session.begin():

            # Tenant
            tenant = (await session.execute(
                select(Tenant).where(Tenant.id == DEMO_TENANT_ID)
            )).scalar_one_or_none()
            if not tenant:
                tenant = Tenant(
                    id=DEMO_TENANT_ID,
                    name="Apex Petroleum Retailers",
                    slug="apex-petroleum",
                    tenant_type=TenantType.DEALER,
                    status=TenantStatus.ACTIVE,
                    country="IN",
                    currency="INR",
                    timezone="Asia/Kolkata",
                )
                session.add(tenant)
                await session.flush()
                print("  ✓ Tenant created:  Apex Petroleum Retailers")
            else:
                print("  • Tenant exists:   Apex Petroleum Retailers")

            # User
            user = (await session.execute(
                select(User).where(User.email == DEMO_EMAIL)
            )).scalar_one_or_none()
            if not user:
                user = User(
                    id=DEMO_USER_ID,
                    email=DEMO_EMAIL,
                    hashed_password=hash_password(DEMO_PASSWORD),
                    full_name="Station Administrator",
                    is_active=True,
                    is_superuser=True,
                )
                session.add(user)
                await session.flush()
                print(f"  ✓ User created:    {DEMO_EMAIL}")
            else:
                # Ensure password is current
                user.hashed_password = hash_password(DEMO_PASSWORD)
                user.is_active = True
                await session.flush()
                print(f"  • User refreshed:  {DEMO_EMAIL}")

            # Permissions
            perm_objs: list[Permission] = []
            for code, name, domain in PERMISSIONS:
                perm = (await session.execute(
                    select(Permission).where(Permission.code == code)
                )).scalar_one_or_none()
                if not perm:
                    perm = Permission(code=code, name=name, domain=domain,
                                      description=f"Auto-seeded: {name}")
                    session.add(perm)
                    await session.flush()
                perm_objs.append(perm)
            print(f"  ✓ {len(perm_objs)} permissions verified")

            # Role
            role = (await session.execute(
                select(Role).where(Role.code == "station_manager")
            )).scalar_one_or_none()
            if not role:
                role = Role(
                    id=DEMO_ROLE_ID,
                    tenant_id=DEMO_TENANT_ID,
                    code="station_manager",
                    name="Station Manager",
                    description="Full operational access to retail station",
                    is_template=False,
                    is_active=True,
                )
                session.add(role)
                await session.flush()
                print("  ✓ Role created:    station_manager")
            else:
                print("  • Role exists:     station_manager")

            # Role → Permission mappings
            for perm in perm_objs:
                rp = (await session.execute(
                    select(RolePermission).where(
                        RolePermission.role_id == role.id,
                        RolePermission.permission_id == perm.id,
                    )
                )).scalar_one_or_none()
                if not rp:
                    session.add(RolePermission(role_id=role.id, permission_id=perm.id))
            await session.flush()

            # Role assignment: bind demo user to demo tenant with this role
            ra = (await session.execute(
                select(RoleAssignment).where(
                    RoleAssignment.user_id == user.id,
                    RoleAssignment.tenant_id == DEMO_TENANT_ID,
                )
            )).scalar_one_or_none()
            if not ra:
                session.add(RoleAssignment(
                    user_id=user.id,
                    role_id=role.id,
                    tenant_id=DEMO_TENANT_ID,
                    validity_start=date.today(),
                    is_active=True,
                ))
                await session.flush()
                print("  ✓ Role assignment: admin → station_manager @ Apex Petroleum")
            else:
                print("  • Role assignment: exists")

    print()

    # ── 2. Tenant-scoped objects (Node, Products, Assets) via tenant_session ───
    async with tenant_session(DEMO_TENANT_ID) as session:

        # Node (Station)
        node = (await session.execute(
            select(Node).where(Node.id == DEMO_NODE_ID)
        )).scalar_one_or_none()
        if not node:
            node = Node(
                id=DEMO_NODE_ID,
                tenant_id=DEMO_TENANT_ID,
                name="Central Station RO-001",
                code="RO-001",
                node_type=NodeType.STATION,
            )
            session.add(node)
            await session.flush()
            print("  ✓ Node created:    RO-001 (Station)")
        else:
            print("  • Node exists:     RO-001")

        # Products
        p_ms = (await session.execute(
            select(Product).where(Product.tenant_id == DEMO_TENANT_ID, Product.code == "MS")
        )).scalar_one_or_none()
        if not p_ms:
            p_ms = Product(
                tenant_id=DEMO_TENANT_ID,
                code="MS",
                name="Motor Spirit (Petrol)",
                category=ProductCategory.MOTOR_SPIRIT,
                default_uom_code="L",
                standard_uom_code="L",
            )
            session.add(p_ms)
            await session.flush()

        p_hsd = (await session.execute(
            select(Product).where(Product.tenant_id == DEMO_TENANT_ID, Product.code == "HSD")
        )).scalar_one_or_none()
        if not p_hsd:
            p_hsd = Product(
                tenant_id=DEMO_TENANT_ID,
                code="HSD",
                name="High Speed Diesel",
                category=ProductCategory.HIGH_SPEED_DIESEL,
                default_uom_code="L",
                standard_uom_code="L",
            )
            session.add(p_hsd)
            await session.flush()

        print("  ✓ Products:        MS Petrol, HSD Diesel")

        # Grades
        g_ms = (await session.execute(
            select(ProductGrade).where(ProductGrade.tenant_id == DEMO_TENANT_ID, ProductGrade.code == "MS-91")
        )).scalar_one_or_none()
        if not g_ms:
            g_ms = ProductGrade(
                tenant_id=DEMO_TENANT_ID,
                product_id=p_ms.id,
                code="MS-91",
                name="MS 91 Octane",
                reference_density_kg_per_l=Decimal("0.7400"),
                reference_temp_celsius=Decimal("15.0"),
            )
            session.add(g_ms)
            await session.flush()

        g_hsd = (await session.execute(
            select(ProductGrade).where(ProductGrade.tenant_id == DEMO_TENANT_ID, ProductGrade.code == "HSD-BS6")
        )).scalar_one_or_none()
        if not g_hsd:
            g_hsd = ProductGrade(
                tenant_id=DEMO_TENANT_ID,
                product_id=p_hsd.id,
                code="HSD-BS6",
                name="HSD BS-VI",
                reference_density_kg_per_l=Decimal("0.8300"),
                reference_temp_celsius=Decimal("15.0"),
            )
            session.add(g_hsd)
            await session.flush()

        print("  ✓ Grades:          MS-91, HSD-BS6")

        # Storage Tanks
        t_ms = (await session.execute(
            select(StorageTank).where(StorageTank.node_id == DEMO_NODE_ID, StorageTank.code == "TK-01")
        )).scalar_one_or_none()
        if not t_ms:
            session.add(StorageTank(
                tenant_id=DEMO_TENANT_ID,
                node_id=DEMO_NODE_ID,
                product_id=p_ms.id,
                code="TK-01",
                label="Tank 1 — MS Petrol (20 KL)",
                capacity_litres=Decimal("20000.0000"),
                status=TankStatus.ACTIVE,
            ))

        t_hsd = (await session.execute(
            select(StorageTank).where(StorageTank.node_id == DEMO_NODE_ID, StorageTank.code == "TK-02")
        )).scalar_one_or_none()
        if not t_hsd:
            session.add(StorageTank(
                tenant_id=DEMO_TENANT_ID,
                node_id=DEMO_NODE_ID,
                product_id=p_hsd.id,
                code="TK-02",
                label="Tank 2 — HSD Diesel (25 KL)",
                capacity_litres=Decimal("25000.0000"),
                status=TankStatus.ACTIVE,
            ))

        await session.flush()
        print("  ✓ Tanks:           TK-01 (MS 20 KL), TK-02 (HSD 25 KL)")

        # Dispensers & Nozzles
        d1 = (await session.execute(
            select(Dispenser).where(Dispenser.node_id == DEMO_NODE_ID, Dispenser.code == "DU-01")
        )).scalar_one_or_none()
        if not d1:
            d1 = Dispenser(
                tenant_id=DEMO_TENANT_ID,
                node_id=DEMO_NODE_ID,
                code="DU-01",
                label="Dispenser Unit 01 (Forecourt A)",
                status=DispenserStatus.ACTIVE,
            )
            session.add(d1)
            await session.flush()

            session.add_all([
                Nozzle(
                    tenant_id=DEMO_TENANT_ID,
                    dispenser_id=d1.id,
                    product_id=p_ms.id,
                    code="NZ-01",
                    label="Nozzle 1 — MS Petrol",
                    status=NozzleStatus.ACTIVE,
                    meter_rollover_limit=Decimal("99999.9999"),
                ),
                Nozzle(
                    tenant_id=DEMO_TENANT_ID,
                    dispenser_id=d1.id,
                    product_id=p_hsd.id,
                    code="NZ-02",
                    label="Nozzle 2 — HSD Diesel",
                    status=NozzleStatus.ACTIVE,
                    meter_rollover_limit=Decimal("99999.9999"),
                ),
            ])
            await session.flush()
            print("  ✓ Dispenser:       DU-01 with 2 nozzles (MS, HSD)")
        else:
            print("  • Dispenser:       DU-01 exists")

        # Station Prices
        now = datetime.now(timezone.utc)

        sp_ms = (await session.execute(
            select(StationPrice).where(
                StationPrice.node_id == DEMO_NODE_ID,
                StationPrice.product_id == p_ms.id,
            )
        )).scalar_one_or_none()
        if not sp_ms:
            session.add(StationPrice(
                tenant_id=DEMO_TENANT_ID,
                node_id=DEMO_NODE_ID,
                product_id=p_ms.id,
                grade_id=g_ms.id,
                selling_price=Decimal("102.5000"),
                currency="INR",
                effective_from=now - timedelta(days=7),
            ))

        sp_hsd = (await session.execute(
            select(StationPrice).where(
                StationPrice.node_id == DEMO_NODE_ID,
                StationPrice.product_id == p_hsd.id,
            )
        )).scalar_one_or_none()
        if not sp_hsd:
            session.add(StationPrice(
                tenant_id=DEMO_TENANT_ID,
                node_id=DEMO_NODE_ID,
                product_id=p_hsd.id,
                grade_id=g_hsd.id,
                selling_price=Decimal("89.2000"),
                currency="INR",
                effective_from=now - timedelta(days=7),
            ))

        await session.flush()
        print("  ✓ Prices:          MS ₹102.50/L, HSD ₹89.20/L")

        # Active Shift
        s1 = (await session.execute(
            select(Shift).where(
                Shift.node_id == DEMO_NODE_ID,
                Shift.shift_number == "SH-2026-001",
            )
        )).scalar_one_or_none()
        if not s1:
            s1 = Shift(
                tenant_id=DEMO_TENANT_ID,
                node_id=DEMO_NODE_ID,
                shift_number="SH-2026-001",
                status=ShiftStatus.OPEN,
                assigned_to=DEMO_USER_ID,
                open_time=now - timedelta(hours=3),
            )
            session.add(s1)
            await session.flush()

            # Opening meter readings for each nozzle
            nz_rows = (await session.execute(
                select(Nozzle).where(Nozzle.dispenser_id == d1.id)
            )).scalars().all()
            for nz in nz_rows:
                session.add(MeterReading(
                    tenant_id=DEMO_TENANT_ID,
                    shift_id=s1.id,
                    nozzle_id=nz.id,
                    reading_type=ReadingType.OPENING,
                    reading_value=Decimal("12500.0000"),
                    recorded_by=DEMO_USER_ID,
                ))
            await session.flush()
            print("  ✓ Shift:           SH-2026-001 OPEN (3 h ago)")
        else:
            print("  • Shift:           SH-2026-001 exists")

        # Compliance item
        ci = (await session.execute(
            select(ComplianceItem).where(
                ComplianceItem.node_id == DEMO_NODE_ID,
                ComplianceItem.reference_number == "CCOE-EXP-2026",
            )
        )).scalar_one_or_none()
        if not ci:
            session.add(ComplianceItem(
                tenant_id=DEMO_TENANT_ID,
                node_id=DEMO_NODE_ID,
                item_type="PETROLEUM_LICENSE",
                authority="Petroleum and Explosives Safety Organisation",
                reference_number="CCOE-EXP-2026",
                issue_date=now - timedelta(days=300),
                expiry_date=now + timedelta(days=65),
                alert_days=30,
                is_active=True,
            ))
            await session.flush()
            print("  ✓ Compliance:      CCOE license (expires in 65 days)")
        else:
            print("  • Compliance:      CCOE entry exists")

    print()
    print("✅  Seed complete!")
    print("=" * 52)
    print(f"  Email:      {DEMO_EMAIL}")
    print(f"  Password:   {DEMO_PASSWORD}")
    print(f"  Tenant:     Apex Petroleum Retailers")
    print(f"  Station:    RO-001")
    print(f"  API docs:   http://localhost:8000/api/v1/docs")
    print(f"  Frontend:   http://localhost:3000/login")
    print("=" * 52)


if __name__ == "__main__":
    asyncio.run(seed())
