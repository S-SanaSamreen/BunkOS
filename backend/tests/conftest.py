"""Pytest configuration and fixtures."""

import asyncio
import sys

import pytest
from httpx import ASGITransport, AsyncClient

# On Windows, psycopg async requires SelectorEventLoop rather than ProactorEventLoop
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from app.core.database import async_session_factory
from app.main import app


@pytest.fixture
async def async_client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.fixture
async def db_session():
    """Provides a clean async SQLAlchemy session using runtime role bunkos_app."""
    async with async_session_factory() as session:
        yield session
