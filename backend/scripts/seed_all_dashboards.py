"""Seed permissions and users for all BunkOS dashboards.

Ensures:
1. `admin@bunkos.demo` has all 5 workspace permissions:
   - platform:admin -> /control
   - station:manage, station:read, etc. -> /station
   - enterprise:read, enterprise:config:manage -> /enterprise
   - network:read, network:manage -> /network
   - customer:read, customer:portal -> /customer
2. Creates dedicated role-based logins for each individual dashboard.
"""

import asyncio
from datetime import date
import sys
import uuid

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.database import migrator_engine
from app.core.security import hash_password
from app.domains.platform.models import (
    Permission, Role, RolePermission, RoleAssignment, User
)

DEMO_TENANT_ID = uuid.UUID("a0000000-0000-0000-0000-000000000001")
DEFAULT_PASSWORD = "Password123!"

ALL_PERMISSIONS = [
    # Platform / Control Plane (/control)
    ("platform:admin", "Platform Super Administrator", "platform"),
    ("platform:audit:read", "View Global Audit Logs", "platform"),

    # Station Operations (/station)
    ("station:read", "View Station Operations", "station"),
    ("station:config:manage", "Manage Station Assets and Config", "station"),
    ("station:config:view", "View Station Assets and Config", "station"),
    ("station:price:manage", "Manage Station Prices", "station"),
    ("shift:view", "View Shifts", "station"),
    ("shift:open", "Open New Shift", "station"),
    ("station:shift:enter", "Enter Shift and Readings", "station"),
    ("shift:submit", "Close and Submit Shift", "station"),
    ("shift:verify", "Verify Shift and Corrections", "station"),
    ("station:asset:manage", "Manage Dispensers and Tanks", "station"),
    ("station:receipt:manage", "Manage Fuel Receipts", "station"),
    ("station:receipt:view", "View Fuel Receipts", "station"),
    ("station:credit:manage", "Manage Station Credit", "station"),
    ("station:credit:view", "View Station Credit", "station"),
    ("station:compliance:manage", "Manage Station Compliance", "station"),
    ("station:compliance:view", "View Station Compliance", "station"),
    ("station:maintenance:manage", "Manage Maintenance Requests", "station"),
    ("station:maintenance:view", "View Maintenance Requests", "station"),
    ("station:audit:conduct", "Conduct Station Audits", "station"),
    ("station:audit:manage", "Manage Station Audits", "station"),
    ("station:audit:view", "View Station Audits", "station"),

    # Enterprise (/enterprise)
    ("enterprise:read", "View Enterprise Hierarchy", "enterprise"),
    ("enterprise:config:manage", "Manage Enterprise Configuration", "enterprise"),

    # Network (/network)
    ("network:read", "View Network & Logistics", "network"),
    ("network:manage", "Manage Supply Chain & Depots", "network"),

    # Customer Portal (/customer)
    ("customer:read", "View Customer Accounts", "customer"),
    ("customer:portal", "Access B2B Customer Portal", "customer"),

    # Logistics (/logistics)
    ("logistics:view", "View Logistics, Loadings and Trips", "logistics"),
    ("logistics:manage", "Manage Terminal Loadings and Assets", "logistics"),
    ("logistics:dispatch", "Dispatch Tanker Trips", "logistics"),
    ("logistics:trip", "Update In-Transit Status", "logistics"),
    ("logistics:receive", "Receive Custody at Station", "logistics"),
]

USERS_CONFIG = [
    {
        "email": "admin@bunkos.demo",
        "full_name": "System Administrator",
        "role_code": "super_admin",
        "role_name": "Super Administrator (All Dashboards)",
        "perms": [p[0] for p in ALL_PERMISSIONS],
    },
    {
        "email": "logistics@bunkos.demo",
        "full_name": "Logistics Dispatcher",
        "role_code": "logistics_dispatcher_demo",
        "role_name": "Logistics & Fleet Dispatcher",
        "perms": [p[0] for p in ALL_PERMISSIONS if p[0].startswith("logistics:")],
    },
    {
        "email": "station@bunkos.demo",
        "full_name": "Station Manager",
        "role_code": "station_manager_demo",
        "role_name": "Retail Station Manager",
        "perms": [p[0] for p in ALL_PERMISSIONS if p[0].startswith("station:") or p[0].startswith("shift:")],
    },
    {
        "email": "control@bunkos.demo",
        "full_name": "Platform Operator",
        "role_code": "control_admin_demo",
        "role_name": "Control Plane Administrator",
        "perms": [p[0] for p in ALL_PERMISSIONS if p[0].startswith("platform:")],
    },
    {
        "email": "enterprise@bunkos.demo",
        "full_name": "Enterprise Executive",
        "role_code": "enterprise_exec_demo",
        "role_name": "Enterprise Manager",
        "perms": [p[0] for p in ALL_PERMISSIONS if p[0].startswith("enterprise:")],
    },
    {
        "email": "network@bunkos.demo",
        "full_name": "Logistics Controller",
        "role_code": "network_mgr_demo",
        "role_name": "Network & Logistics Manager",
        "perms": [p[0] for p in ALL_PERMISSIONS if p[0].startswith("network:")],
    },
    {
        "email": "customer@bunkos.demo",
        "full_name": "B2B Fleet Customer",
        "role_code": "customer_demo",
        "role_name": "Commercial Customer Representative",
        "perms": [p[0] for p in ALL_PERMISSIONS if p[0].startswith("customer:")],
    },
]

migrator_sf = async_sessionmaker(
    bind=migrator_engine, class_=AsyncSession, expire_on_commit=False
)


async def seed():
    print("🌱 Setting up permissions and role-based accounts for all dashboards...\n")

    async with migrator_sf() as session:
        async with session.begin():
            # 1. Seed all permissions
            perm_map = {}
            for code, name, domain in ALL_PERMISSIONS:
                res = await session.execute(
                    select(Permission).where(Permission.code == code)
                )
                perm = res.scalar_one_or_none()
                if not perm:
                    perm = Permission(code=code, name=name, domain=domain)
                    session.add(perm)
                    await session.flush()
                perm_map[code] = perm
            print(f"  ✓ {len(perm_map)} permissions active")

            # 2. Seed Users, Roles, and Assignments
            for cfg in USERS_CONFIG:
                # User
                u_res = await session.execute(
                    select(User).where(User.email == cfg["email"])
                )
                user = u_res.scalar_one_or_none()
                if not user:
                    user = User(
                        email=cfg["email"],
                        hashed_password=hash_password(DEFAULT_PASSWORD),
                        full_name=cfg["full_name"],
                        is_active=True,
                        is_superuser=(cfg["role_code"] == "super_admin"),
                    )
                    session.add(user)
                    await session.flush()
                else:
                    user.hashed_password = hash_password(DEFAULT_PASSWORD)
                    user.is_active = True
                    await session.flush()

                # Role
                r_res = await session.execute(
                    select(Role).where(
                        Role.code == cfg["role_code"],
                        Role.tenant_id == DEMO_TENANT_ID,
                    )
                )
                role = r_res.scalar_one_or_none()
                if not role:
                    role = Role(
                        tenant_id=DEMO_TENANT_ID,
                        code=cfg["role_code"],
                        name=cfg["role_name"],
                        is_active=True,
                    )
                    session.add(role)
                    await session.flush()

                # Role-Permissions
                for perm_code in cfg["perms"]:
                    perm_obj = perm_map[perm_code]
                    rp_res = await session.execute(
                        select(RolePermission).where(
                            RolePermission.role_id == role.id,
                            RolePermission.permission_id == perm_obj.id,
                        )
                    )
                    if not rp_res.scalar_one_or_none():
                        session.add(
                            RolePermission(
                                role_id=role.id,
                                permission_id=perm_obj.id,
                            )
                        )
                await session.flush()

                # Role Assignment
                ra_res = await session.execute(
                    select(RoleAssignment).where(
                        RoleAssignment.user_id == user.id,
                        RoleAssignment.role_id == role.id,
                        RoleAssignment.tenant_id == DEMO_TENANT_ID,
                    )
                )
                if not ra_res.scalar_one_or_none():
                    session.add(
                        RoleAssignment(
                            user_id=user.id,
                            role_id=role.id,
                            tenant_id=DEMO_TENANT_ID,
                            validity_start=date.today(),
                            is_active=True,
                        )
                    )
                    await session.flush()

                print(f"  ✓ Configured: {cfg['email']:<24} -> Role: {cfg['role_code']}")

    print("\n✅ All dashboard accounts configured successfully!")


if __name__ == "__main__":
    asyncio.run(seed())
