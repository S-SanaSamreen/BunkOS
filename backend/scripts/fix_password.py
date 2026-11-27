"""Quick script: verify and fix password hash for demo user."""
import asyncio, sys
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from app.core.database import migrator_engine
from app.core.security import hash_password, verify_password

migrator_session_factory = async_sessionmaker(
    bind=migrator_engine, class_=AsyncSession, expire_on_commit=False
)

DEMO_EMAIL = "admin@bunkos.local"
DEMO_PASSWORD = "Password123!"

async def fix():
    async with migrator_session_factory() as session:
        async with session.begin():
            res = await session.execute(
                text("SELECT email, hashed_password FROM users WHERE email = :e"),
                {"e": DEMO_EMAIL},
            )
            row = res.fetchone()
            if not row:
                print("User not found!")
                return
            print("Email:", row.email)
            print("Stored hash prefix:", row.hashed_password[:40])
            valid = verify_password(DEMO_PASSWORD, row.hashed_password)
            print("Password valid?", valid)
            if not valid:
                new_hash = hash_password(DEMO_PASSWORD)
                await session.execute(
                    text("UPDATE users SET hashed_password = :h WHERE email = :e"),
                    {"h": new_hash, "e": DEMO_EMAIL},
                )
                print("Hash updated. Verifying new hash:", verify_password(DEMO_PASSWORD, new_hash))
            else:
                print("Hash is correct. No update needed.")

asyncio.run(fix())
