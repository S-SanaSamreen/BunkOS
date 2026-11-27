import sys, os, asyncio
from datetime import date
# Ensure the app package can be imported
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'app'))
import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from app.core.database import migrator_engine
from app.domains.platform.models import User, Role, RoleAssignment

async def list_users():
    async_session = async_sessionmaker(bind=migrator_engine, class_=AsyncSession, expire_on_commit=False)
    async with async_session() as session:
        # List all users
        result = await session.execute(select(User.email, User.full_name))
        print("\nUsers:")
        for email, name in result.fetchall():
            print(f"{email} -> {name}")
        # List role assignments
        ra = await session.execute(
            select(User.email, Role.code)
            .join(RoleAssignment, RoleAssignment.user_id == User.id)
            .join(Role, Role.id == RoleAssignment.role_id)
        )
        print("\nRole assignments:")
        for email, role_code in ra.fetchall():
            print(f"{email}: {role_code}")

if __name__ == '__main__':
    asyncio.run(list_users())

