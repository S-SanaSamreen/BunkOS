"""Seed refinery and intelligence workspace permissions and demo accounts."""
import asyncio, sys, uuid
from datetime import date

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.database import migrator_engine
from app.core.security import hash_password
from app.domains.platform.models import Permission, Role, RolePermission, RoleAssignment, User

DEMO_TENANT_ID = uuid.UUID("a0000000-0000-0000-0000-000000000001")
DEFAULT_PASSWORD = "Password123!"

NEW_PERMISSIONS = [
    ("refinery:view",       "View Refinery & Trade",          "refinery"),
    ("refinery:manage",     "Manage Refinery & Trade",        "refinery"),
    ("analytics:view",      "View Analytics & Intelligence",  "intelligence"),
    ("analytics:export",    "Export Analytics Reports",       "intelligence"),
    ("intelligence:read",   "Access Intelligence Workspace",  "intelligence"),
]

NEW_USERS = [
    {
        "email": "refinery@bunkos.demo",
        "full_name": "Refinery & Trade Manager",
        "role_code": "refinery_manager_demo",
        "role_name": "Refinery & Trade Manager",
        "perms": ["refinery:view", "refinery:manage"],
    },
    {
        "email": "analyst@bunkos.demo",
        "full_name": "Intelligence Analyst",
        "role_code": "intelligence_analyst_demo",
        "role_name": "Analytics & Intelligence Analyst",
        "perms": ["analytics:view", "analytics:export", "intelligence:read"],
    },
]

migrator_sf = async_sessionmaker(bind=migrator_engine, class_=AsyncSession, expire_on_commit=False)


async def seed():
    print("Seeding refinery and intelligence permissions and accounts...\n")
    async with migrator_sf() as session:
        async with session.begin():
            perm_map = {}
            for code, name, domain in NEW_PERMISSIONS:
                res = await session.execute(select(Permission).where(Permission.code == code))
                perm = res.scalar_one_or_none()
                if not perm:
                    perm = Permission(code=code, name=name, domain=domain)
                    session.add(perm)
                    await session.flush()
                perm_map[code] = perm
            print(f"  {len(perm_map)} permissions ready")

            # Also add refinery/intelligence perms to admin
            admin_res = await session.execute(select(User).where(User.email == "admin@bunkos.demo"))
            admin_user = admin_res.scalar_one_or_none()
            if admin_user:
                admin_role_res = await session.execute(
                    select(Role).where(Role.code == "super_admin", Role.tenant_id == DEMO_TENANT_ID)
                )
                admin_role = admin_role_res.scalar_one_or_none()
                if admin_role:
                    for perm in perm_map.values():
                        rp_res = await session.execute(
                            select(RolePermission).where(
                                RolePermission.role_id == admin_role.id,
                                RolePermission.permission_id == perm.id,
                            )
                        )
                        if not rp_res.scalar_one_or_none():
                            session.add(RolePermission(role_id=admin_role.id, permission_id=perm.id))
                    await session.flush()
                    print("  admin@bunkos.demo updated with refinery + intelligence perms")

            for cfg in NEW_USERS:
                u_res = await session.execute(select(User).where(User.email == cfg["email"]))
                user = u_res.scalar_one_or_none()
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

                r_res = await session.execute(
                    select(Role).where(Role.code == cfg["role_code"], Role.tenant_id == DEMO_TENANT_ID)
                )
                role = r_res.scalar_one_or_none()
                if not role:
                    role = Role(tenant_id=DEMO_TENANT_ID, code=cfg["role_code"], name=cfg["role_name"], is_active=True)
                    session.add(role)
                    await session.flush()

                for p_code in cfg["perms"]:
                    perm_obj = perm_map.get(p_code)
                    if not perm_obj:
                        continue
                    rp_res = await session.execute(
                        select(RolePermission).where(
                            RolePermission.role_id == role.id,
                            RolePermission.permission_id == perm_obj.id,
                        )
                    )
                    if not rp_res.scalar_one_or_none():
                        session.add(RolePermission(role_id=role.id, permission_id=perm_obj.id))

                ra_res = await session.execute(
                    select(RoleAssignment).where(
                        RoleAssignment.user_id == user.id,
                        RoleAssignment.role_id == role.id,
                        RoleAssignment.tenant_id == DEMO_TENANT_ID,
                    )
                )
                if not ra_res.scalar_one_or_none():
                    session.add(RoleAssignment(
                        user_id=user.id, role_id=role.id,
                        tenant_id=DEMO_TENANT_ID,
                        validity_start=date.today(), is_active=True,
                    ))
                await session.flush()
                print(f"  {cfg['email']:<30} -> {cfg['role_name']}")

    print("\nDone. Password for all accounts: Password123!")


if __name__ == "__main__":
    asyncio.run(seed())
