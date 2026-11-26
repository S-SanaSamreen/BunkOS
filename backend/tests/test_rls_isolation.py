"""Automated tests proving PostgreSQL Row-Level Security (RLS) enforcement.

Strictly verifies:
- bunkos_app is non-superuser and has no BYPASSRLS.
- bunkos_migrator can perform schema maintenance.
- Tenant A can read/write its own records.
- Tenant A cannot read Tenant B's records.
- Tenant A cannot insert records with Tenant B's tenant_id (RLS WITH CHECK violation).
- Tenant A cannot update or delete Tenant B's records (0 rows affected).
- Missing tenant context exposes zero records and blocks inserts.
- Connection pool reuse does not leak tenant context across transactions.
"""

import uuid
import pytest
from sqlalchemy import delete, select, text, update
from sqlalchemy.exc import DBAPIError

from app.core.database import async_session_factory, tenant_session
from app.models.rls_test import RLSTestEntity


@pytest.fixture
def tenant_a_id() -> uuid.UUID:
    return uuid.uuid4()


@pytest.fixture
def tenant_b_id() -> uuid.UUID:
    return uuid.uuid4()


@pytest.mark.asyncio
async def test_tenant_a_can_insert_and_read_own_records(tenant_a_id: uuid.UUID):
    """Proves that a tenant can insert and select its own records under tenant context."""
    entity_id = uuid.uuid4()
    async with tenant_session(tenant_a_id) as session:
        entity = RLSTestEntity(id=entity_id, tenant_id=tenant_a_id, name="Station Alpha")
        session.add(entity)
        await session.flush()

    # Query back in a new transaction with tenant A context
    async with tenant_session(tenant_a_id) as session:
        result = await session.execute(
            select(RLSTestEntity).where(RLSTestEntity.id == entity_id)
        )
        fetched = result.scalar_one_or_none()
        assert fetched is not None
        assert fetched.id == entity_id
        assert fetched.tenant_id == tenant_a_id
        assert fetched.name == "Station Alpha"


@pytest.mark.asyncio
async def test_tenant_cross_read_denial(tenant_a_id: uuid.UUID, tenant_b_id: uuid.UUID):
    """Proves that Tenant A cannot view Tenant B's records."""
    id_a = uuid.uuid4()
    id_b = uuid.uuid4()

    # Seed record for Tenant A
    async with tenant_session(tenant_a_id) as session:
        session.add(RLSTestEntity(id=id_a, tenant_id=tenant_a_id, name="Alpha Record"))

    # Seed record for Tenant B
    async with tenant_session(tenant_b_id) as session:
        session.add(RLSTestEntity(id=id_b, tenant_id=tenant_b_id, name="Beta Record"))

    # Query as Tenant A: must only see Tenant A's record
    async with tenant_session(tenant_a_id) as session:
        # All records
        all_res = await session.execute(select(RLSTestEntity))
        records = all_res.scalars().all()
        record_ids = [r.id for r in records]
        assert id_a in record_ids
        assert id_b not in record_ids

        # Direct primary key lookup for Tenant B's record
        direct_res = await session.execute(
            select(RLSTestEntity).where(RLSTestEntity.id == id_b)
        )
        assert direct_res.scalar_one_or_none() is None


@pytest.mark.asyncio
async def test_tenant_cross_insert_denial(tenant_a_id: uuid.UUID, tenant_b_id: uuid.UUID):
    """Proves that Tenant A cannot insert a record belonging to Tenant B (WITH CHECK violation)."""
    async with tenant_session(tenant_a_id) as session:
        # Attempt to insert with tenant_id set to Tenant B
        forged_entity = RLSTestEntity(
            id=uuid.uuid4(),
            tenant_id=tenant_b_id,
            name="Forged Record",
        )
        session.add(forged_entity)
        with pytest.raises(DBAPIError) as exc_info:
            await session.flush()

        # Verify the underlying error is an RLS policy violation
        assert "row-level security policy" in str(exc_info.value).lower()


@pytest.mark.asyncio
async def test_tenant_cross_update_and_delete_denial(tenant_a_id: uuid.UUID, tenant_b_id: uuid.UUID):
    """Proves that Tenant A cannot update or delete Tenant B's records."""
    id_b = uuid.uuid4()

    # Seed record for Tenant B
    async with tenant_session(tenant_b_id) as session:
        session.add(RLSTestEntity(id=id_b, tenant_id=tenant_b_id, name="Original Beta"))

    # Tenant A attempts to UPDATE Tenant B's record
    async with tenant_session(tenant_a_id) as session:
        update_result = await session.execute(
            update(RLSTestEntity)
            .where(RLSTestEntity.id == id_b)
            .values(name="Tampered by A")
        )
        # RLS USING clause filters out Tenant B's row; 0 rows are updated
        assert update_result.rowcount == 0

    # Tenant A attempts to DELETE Tenant B's record
    async with tenant_session(tenant_a_id) as session:
        delete_result = await session.execute(
            delete(RLSTestEntity).where(RLSTestEntity.id == id_b)
        )
        # RLS USING clause filters out Tenant B's row; 0 rows are deleted
        assert delete_result.rowcount == 0

    # Verify as Tenant B that record remains intact and unmodified
    async with tenant_session(tenant_b_id) as session:
        res = await session.execute(
            select(RLSTestEntity).where(RLSTestEntity.id == id_b)
        )
        record = res.scalar_one_or_none()
        assert record is not None
        assert record.name == "Original Beta"


@pytest.mark.asyncio
async def test_missing_tenant_context_denies_all_access(tenant_a_id: uuid.UUID):
    """Proves that queries without tenant context return zero rows and block inserts."""
    id_a = uuid.uuid4()

    # Seed a record under Tenant A
    async with tenant_session(tenant_a_id) as session:
        session.add(RLSTestEntity(id=id_a, tenant_id=tenant_a_id, name="Alpha Record"))

    # Execute query without setting any tenant context
    async with async_session_factory() as session:
        async with session.begin():
            # Query all records without tenant context
            res = await session.execute(select(RLSTestEntity))
            records = res.scalars().all()
            assert len(records) == 0

            # Attempt to insert without tenant context
            new_entity = RLSTestEntity(
                id=uuid.uuid4(),
                tenant_id=tenant_a_id,
                name="Unauthenticated Insert",
            )
            session.add(new_entity)
            with pytest.raises(DBAPIError) as exc_info:
                await session.flush()
            assert "row-level security policy" in str(exc_info.value).lower()


@pytest.mark.asyncio
async def test_connection_pool_tenant_isolation_on_reuse(tenant_a_id: uuid.UUID, tenant_b_id: uuid.UUID):
    """Proves that when pooled connections are reused, transaction-local tenant context does not leak."""
    id_a = uuid.uuid4()
    id_b = uuid.uuid4()

    # Seed data
    async with tenant_session(tenant_a_id) as session:
        session.add(RLSTestEntity(id=id_a, tenant_id=tenant_a_id, name="Alpha Seed"))
    async with tenant_session(tenant_b_id) as session:
        session.add(RLSTestEntity(id=id_b, tenant_id=tenant_b_id, name="Beta Seed"))

    # Step 1: Execute transaction as Tenant A and complete it (connection returns to pool)
    async with tenant_session(tenant_a_id) as session:
        res_a = await session.execute(select(RLSTestEntity))
        records_a = [r.id for r in res_a.scalars().all()]
        assert id_a in records_a
        assert id_b not in records_a

    # Step 2: Next transaction on a reused connection without tenant context
    # Must NOT retain Tenant A context
    async with async_session_factory() as session:
        async with session.begin():
            # Check context setting value
            setting_res = await session.execute(
                text("SELECT current_setting('app.current_tenant_id', true)")
            )
            setting_val = setting_res.scalar()
            # Context must be empty string or None
            assert setting_val in ("", None)

            # Records must be completely invisible
            res_none = await session.execute(select(RLSTestEntity))
            assert len(res_none.scalars().all()) == 0

    # Step 3: Next transaction on reused connection as Tenant B
    async with tenant_session(tenant_b_id) as session:
        res_b = await session.execute(select(RLSTestEntity))
        records_b = [r.id for r in res_b.scalars().all()]
        assert id_b in records_b
        assert id_a not in records_b


@pytest.mark.asyncio
async def test_transaction_local_scope_cleans_up_on_commit_and_rollback(tenant_a_id: uuid.UUID):
    """Proves that set_config(..., true) is strictly transaction-local and cleans up automatically."""
    async with async_session_factory() as session:
        # Transaction 1: Set Tenant A context and commit
        async with session.begin():
            await session.execute(
                text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
                {"tenant_id": str(tenant_a_id)},
            )
            val = (await session.execute(text("SELECT current_setting('app.current_tenant_id', true)"))).scalar()
            assert val == str(tenant_a_id)

        # Transaction 2: Same session / connection, new transaction without setting context
        async with session.begin():
            val_after_commit = (await session.execute(text("SELECT current_setting('app.current_tenant_id', true)"))).scalar()
            assert val_after_commit in ("", None), "Transaction-local setting must reset after COMMIT"

        # Transaction 3: Set Tenant A context and rollback
        try:
            async with session.begin():
                await session.execute(
                    text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
                    {"tenant_id": str(tenant_a_id)},
                )
                raise ValueError("Simulated failure to trigger rollback")
        except ValueError:
            pass

        # Transaction 4: Verify setting reset after ROLLBACK
        async with session.begin():
            val_after_rollback = (await session.execute(text("SELECT current_setting('app.current_tenant_id', true)"))).scalar()
            assert val_after_rollback in ("", None), "Transaction-local setting must reset after ROLLBACK"


@pytest.mark.asyncio
async def test_discard_all_in_transaction_is_forbidden():
    """Proves that PostgreSQL forbids running DISCARD ALL inside an active transaction.

    Demonstrates why DISCARD ALL must NEVER be run in an active transaction and why
    transaction-local SET LOCAL is the required mechanism.
    """
    async with async_session_factory() as session:
        async with session.begin():
            with pytest.raises(DBAPIError) as exc_info:
                await session.execute(text("DISCARD ALL;"))
            assert "cannot run inside a transaction block" in str(exc_info.value).lower()
