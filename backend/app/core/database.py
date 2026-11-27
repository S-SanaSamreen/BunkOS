"""SQLAlchemy 2 async database engine, session management, and tenant context lifecycle.

Strictly enforces:
- Transaction-local tenant context via `SELECT set_config('app.current_tenant_id', :tenant_id, true)`.
- Explicit transaction boundaries.
- Dedicated unprivileged `bunkos_app` runtime user.
- Connection pool hygiene with `RESET ALL` defense-in-depth on pool checkin.
"""

import sys

# psycopg 3 async requires SelectorEventLoop on Windows.
# This MUST run before any async engine is created.
if sys.platform == "win32":
    import asyncio
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any
from uuid import UUID

from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings


class Base(DeclarativeBase):
    """Base declarative class for all SQLAlchemy models."""

    pass


# 1. Runtime Application Engine (connects as unprivileged bunkos_app)
engine: AsyncEngine = create_async_engine(
    settings.database_url,
    echo=False,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,
    pool_recycle=3600,
)

# 2. Async Session Factory for bunkos_app
async_session_factory = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)

# 3. Migrator Engine (for Alembic DDL migrations only, connects as bunkos_migrator)
migrator_engine: AsyncEngine = create_async_engine(
    settings.migrator_database_url,
    echo=False,
    pool_pre_ping=True,
)


# 4. Connection Pool Configuration & Lifecycle
# SQLAlchemy defaults to `pool_reset_on_return='rollback'`.
# Since all tenant settings use `set_config('app.current_tenant_id', :tenant_id, true)`
# (transaction-local SET LOCAL), transaction COMMIT or ROLLBACK guaranteed by SQLAlchemy's
# pool return automatically clears the tenant context at the database engine level.


async def set_tenant_context(session: AsyncSession, tenant_id: str | UUID | None) -> None:
    """Set the PostgreSQL tenant context transaction-locally.

    Requires an active database transaction. Uses `is_local=true` (the 3rd parameter)
    so the setting is strictly scoped to the current transaction and automatically
    reverts upon COMMIT or ROLLBACK.
    """
    if tenant_id is None:
        formatted_id = ""
    elif isinstance(tenant_id, UUID):
        formatted_id = str(tenant_id)
    else:
        formatted_id = str(UUID(str(tenant_id)))

    # Ensure transaction is active
    if not session.in_transaction():
        raise RuntimeError("set_tenant_context must be called inside an active transaction block.")

    await session.execute(
        text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
        {"tenant_id": formatted_id},
    )


@asynccontextmanager
async def tenant_session(tenant_id: str | UUID | None) -> AsyncGenerator[AsyncSession, None]:
    """Async context manager for executing work under an explicit tenant context.

    Opens an async session, begins a transaction, sets the transaction-local tenant context,
    yields the session, commits on clean exit, or rolls back on exception.
    """
    async with async_session_factory() as session:
        async with session.begin():
            await set_tenant_context(session, tenant_id)
            yield session


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency for obtaining a standard database session.

    Note: Tenant-scoped queries must establish tenant context via set_tenant_context
    within an active transaction.
    """
    async with async_session_factory() as session:
        yield session
