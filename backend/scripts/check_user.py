"""Quick check: inspect user active/verified status in DB."""
import asyncio, sys
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from app.core.database import migrator_engine

migrator_sf = async_sessionmaker(bind=migrator_engine, class_=AsyncSession, expire_on_commit=False)

async def run():
    async with migrator_sf() as s:
        r = await s.execute(
            text("SELECT id, email, is_active, is_superuser FROM users WHERE email = :e"),
            {"e": "admin@bunkos.local"},
        )
        row = r.fetchone()
        if row:
            print("id:", row.id)
            print("email:", row.email)
            print("is_active:", row.is_active)
            print("is_superuser:", row.is_superuser)
        else:
            print("User not found!")

asyncio.run(run())
