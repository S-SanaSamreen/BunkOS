"""Seed granular role-based persona accounts for BunkOS dashboards.

Each account logs into the same Apex Petroleum tenant (DEMO_TENANT_ID)
and receives only the permissions, workspace tabs, and action buttons for its role.
"""

import sys, os
import asyncio
# Ensure app package is importable
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from datetime import date
import uuid

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.database import migrator_engine
from app.core.security import hash_password
from app.domains.platform.models import (
    Permission,
    Role,
    RoleAssignment,
    RolePermission,
    User,
)

DEMO_TENANT_ID = uuid.UUID("a0000000-0000-0000-0000-000000000001")
DEFAULT_PASSWORD = "Password123!"

PERSONA_ROLES = [
    {
        "email": "attendant@bunkos.demo",
        "full_name": "Ramesh Kumar (Pump Attendant)",
        "role_code": "pump_attendant",
        "role_name": "Forecourt Pump Attendant",
        "perms": ["station:read", "shift:view", "station:shift:enter", "shift:open"]
    },
    {
        "email": "supervisor@bunkos.demo",
        "full_name": "Priya Nair (Shift Supervisor)",
        "role_code": "shift_supervisor",
        "role_name": "Forecourt Shift Supervisor",
        "perms": [
            "station:read",
            "shift:view",
            "shift:open",
            "station:shift:enter",
            "shift:submit",
            "station:receipt:view",
            "station:receipt:manage",
            "station:config:view"
        ]
    },
    {
        "email": "dispatcher@bunkos.demo",
        "full_name": "Amit Sharma (Logistics Dispatcher)",
        "role_code": "logistics_dispatcher",
        "role_name": "Logistics Dispatcher",
        "perms": ["logistics:view", "logistics:manage", "logistics:dispatch"]
    },
    {
        "email": "driver@bunkos.demo",
        "full_name": "Neha Patel (Tanker Driver)",
        "role_code": "logistics_driver",
        "role_name": "Logistics Driver",
        "perms": ["logistics:view", "logistics:trip", "logistics:receive"]
    },
    {
        "email": "auditor@bunkos.demo",
        "full_name": "Vikram Mehta (Station Auditor)",
        "role_code": "station_auditor",
        "role_name": "Internal Compliance & Station Auditor",
        "perms": [
            "station:read",
            "station:audit:view",
            "station:audit:conduct",
            "station:compliance:view",
            "station:maintenance:view"
        ]
    },
    {
        "email": "pricing@bunkos.demo",
        "full_name": "Ananya Iyer (Pricing & Credit Analyst)",
        "role_code": "pricing_analyst",
        "role_name": "Pricing & Credit Analyst (Read-Only)",
        "perms": ["network:read"]
    },
    {
        "email": "fleet.viewer@bunkos.demo",
        "full_name": "Suresh Patil (Fleet Auditor)",
        "role_code": "fleet_auditor",
        "role_name": "B2B Fleet Auditor (Read-Only)",
        "perms": ["customer:read"]
    },
]

migrator_sf = async_sessionmaker(bind=migrator_engine, class_=AsyncSession, expire_on_commit=False)


async def seed_roles_matrix():
    print("🔐 Seeding granular role-based persona accounts...\n")

    async with migrator_sf() as session:
        async with session.begin():
            perms_res = await session.execute(select(Permission))
            perm_map = {p.code: p for p in perms_res.scalars().all()}

            for cfg in PERSONA_ROLES:
                user = (await session.execute(select(User).where(User.email == cfg["email"])) ).scalar_one_or_none()
                if not user:
                    user = User(
                        email=cfg["email"],
                        hashed_password=hash_password(DEFAULT_PASSWORD),
                        full_name=cfg["full_name"],
                        is_active=True,
                        is_superuser=False,
                    )
                    session.add(user)
                    await session.flush()

                role = (
                    await session.execute(
                        select(Role).where(Role.code == cfg["role_code"], Role.tenant_id == DEMO_TENANT_ID)
                    )
                ).scalar_one_or_none()
                if not role:
                    role = Role(
                        tenant_id=DEMO_TENANT_ID,
                        code=cfg["role_code"],
                        name=cfg["role_name"],
                        is_active=True,
                    )
                    session.add(role)
                    await session.flush()

                for p_code in cfg["perms"]:
                    perm_obj = perm_map.get(p_code)
                    if not perm_obj:
                        continue
                    exists_rp = (
                        await session.execute(
                            select(RolePermission).where(
                                RolePermission.role_id == role.id,
                                RolePermission.permission_id == perm_obj.id,
                            )
                        )
                    ).scalar_one_or_none()
                    if not exists_rp:
                        session.add(RolePermission(role_id=role.id, permission_id=perm_obj.id))

                exists_ra = (
                    await session.execute(
                        select(RoleAssignment).where(
                            RoleAssignment.user_id == user.id,
                            RoleAssignment.role_id == role.id,
                            RoleAssignment.tenant_id == DEMO_TENANT_ID,
                        )
                    )
                ).scalar_one_or_none()
                if not exists_ra:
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
                print(f"  ✓ {cfg['email']:<26} -> {cfg['role_name']}")

    print("\n✅ Role-based persona accounts ready (Password: Password123!)")


if __name__ == "__main__":
    asyncio.run(seed_roles_matrix())
