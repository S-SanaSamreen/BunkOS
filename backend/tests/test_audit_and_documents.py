"""Tests for Audit Events and Document Services (SRS §5.15 PLT-05, PLT-06, §7 BR-01, BR-02, BR-06, BR-18).

Verifies:
- Audit events record actor, action, entity reference, before/after state.
- Audit events are append-only (DB immutability trigger blocks UPDATE/DELETE).
- Multi-tenant RLS isolation on audit_events.
- Document registration with versioning (new version supersedes prior active).
- Document revocation.
- Expiry tracking and expiring-soon query.
- Cross-tenant document isolation via RLS.
"""

from datetime import date, timedelta
import uuid
import pytest
from sqlalchemy import select, text

from app.core.database import tenant_session
from app.domains.audit.models import AuditEvent, AuditSeverity, Document, DocumentStatus
from app.domains.audit.services import AuditService, DocumentService
from app.domains.platform.models import Tenant, TenantType


@pytest.fixture
def tenant_a_id() -> uuid.UUID:
    return uuid.uuid4()


@pytest.fixture
def tenant_b_id() -> uuid.UUID:
    return uuid.uuid4()


async def _seed_tenant(tenant_id: uuid.UUID, name: str, slug_prefix: str) -> None:
    async with tenant_session(tenant_id) as session:
        session.add(Tenant(
            id=tenant_id,
            name=name,
            slug=f"{slug_prefix}-{tenant_id.hex[:6]}",
            tenant_type=TenantType.DEALER,
        ))


@pytest.mark.asyncio
async def test_audit_event_record_and_retrieve(tenant_a_id: uuid.UUID):
    """Proves audit events are recorded with all fields and retrievable by entity."""
    await _seed_tenant(tenant_a_id, "Audit Tenant A", "aud-a")
    actor_id = uuid.uuid4()
    entity_id = uuid.uuid4()
    service = AuditService()

    async with tenant_session(tenant_a_id) as session:
        event = await service.record(
            session=session,
            tenant_id=tenant_a_id,
            action_code="SHIFT.CLOSED",
            entity_type="SHIFT",
            entity_id=entity_id,
            actor_id=actor_id,
            actor_email="manager@example.com",
            severity=AuditSeverity.INFO,
            before_state={"status": "VERIFIED"},
            after_state={"status": "CLOSED"},
            description="Shift closed by manager",
            ip_address="10.0.0.1",
            correlation_id="corr-abc-123",
        )
        assert event.id is not None
        assert event.action_code == "SHIFT.CLOSED"
        assert event.before_state == {"status": "VERIFIED"}
        assert event.after_state == {"status": "CLOSED"}

    async with tenant_session(tenant_a_id) as session:
        history = await service.get_entity_history(
            session=session,
            tenant_id=tenant_a_id,
            entity_type="SHIFT",
            entity_id=entity_id,
        )
        assert len(history) == 1
        assert history[0].actor_id == actor_id
        assert history[0].correlation_id == "corr-abc-123"


@pytest.mark.asyncio
async def test_audit_event_immutability(tenant_a_id: uuid.UUID):
    """Proves audit_events are append-only: UPDATE and DELETE are blocked by DB trigger."""
    await _seed_tenant(tenant_a_id, "Audit Immutable Tenant", "aud-imm")
    service = AuditService()
    event_id = None

    async with tenant_session(tenant_a_id) as session:
        event = await service.record(
            session=session,
            tenant_id=tenant_a_id,
            action_code="JOURNAL.POSTED",
            entity_type="FINANCIAL_JOURNAL",
            description="Journal posted",
        )
        event_id = event.id

    with pytest.raises(Exception) as exc_update:
        async with tenant_session(tenant_a_id) as session:
            await session.execute(
                text("UPDATE audit_events SET description = 'tampered' WHERE id = :id"),
                {"id": event_id},
            )
    assert "immutable" in str(exc_update.value).lower() or "permission denied" in str(exc_update.value).lower()

    with pytest.raises(Exception) as exc_del:
        async with tenant_session(tenant_a_id) as session:
            await session.execute(
                text("DELETE FROM audit_events WHERE id = :id"),
                {"id": event_id},
            )
    assert "immutable" in str(exc_del.value).lower() or "permission denied" in str(exc_del.value).lower()


@pytest.mark.asyncio
async def test_audit_event_rls_cross_tenant_isolation(tenant_a_id: uuid.UUID, tenant_b_id: uuid.UUID):
    """Proves Tenant B cannot read Tenant A's audit events."""
    await _seed_tenant(tenant_a_id, "Audit RLS A", "aud-rls-a")
    await _seed_tenant(tenant_b_id, "Audit RLS B", "aud-rls-b")
    service = AuditService()
    event_id = None

    async with tenant_session(tenant_a_id) as session:
        event = await service.record(
            session=session,
            tenant_id=tenant_a_id,
            action_code="PRICE.UPDATED",
            entity_type="PRICE_LIST",
            description="Price updated",
        )
        event_id = event.id

    async with tenant_session(tenant_b_id) as session:
        res = await session.execute(
            select(AuditEvent).where(AuditEvent.id == event_id)
        )
        assert res.scalar_one_or_none() is None, "Tenant B must NOT see Tenant A audit events"


@pytest.mark.asyncio
async def test_document_registration_and_versioning(tenant_a_id: uuid.UUID):
    """Proves document registration creates v1, and re-registration supersedes prior and creates v2."""
    await _seed_tenant(tenant_a_id, "Doc Tenant A", "doc-a")
    service = DocumentService()

    async with tenant_session(tenant_a_id) as session:
        # Register v1
        doc_v1 = await service.register(
            session=session,
            tenant_id=tenant_a_id,
            document_type="LICENCE",
            reference_code="LIC-001",
            title="Petroleum Retail Licence v1",
            valid_from=date.today(),
            expires_at=date.today() + timedelta(days=365),
        )
        assert doc_v1.version_number == 1
        assert doc_v1.status == DocumentStatus.ACTIVE

    async with tenant_session(tenant_a_id) as session:
        # Register v2 (supersedes v1)
        doc_v2 = await service.register(
            session=session,
            tenant_id=tenant_a_id,
            document_type="LICENCE",
            reference_code="LIC-001",
            title="Petroleum Retail Licence v2 (Renewed)",
            valid_from=date.today(),
            expires_at=date.today() + timedelta(days=730),
        )
        assert doc_v2.version_number == 2
        assert doc_v2.status == DocumentStatus.ACTIVE

    # Verify v1 is now SUPERSEDED
    async with tenant_session(tenant_a_id) as session:
        res = await session.execute(
            select(Document).where(Document.id == doc_v1.id)
        )
        v1_fetched = res.scalar_one_or_none()
        assert v1_fetched is not None
        assert v1_fetched.status == DocumentStatus.SUPERSEDED


@pytest.mark.asyncio
async def test_document_revocation(tenant_a_id: uuid.UUID):
    """Proves a document can be revoked, changing its status to REVOKED."""
    await _seed_tenant(tenant_a_id, "Doc Revoke Tenant", "doc-rev")
    service = DocumentService()

    async with tenant_session(tenant_a_id) as session:
        doc = await service.register(
            session=session,
            tenant_id=tenant_a_id,
            document_type="PERMIT",
            reference_code="PERMIT-007",
            title="Environmental Permit",
        )
        doc_id = doc.id

    async with tenant_session(tenant_a_id) as session:
        revoked = await service.revoke(
            session=session,
            tenant_id=tenant_a_id,
            document_id=doc_id,
        )
        assert revoked.status == DocumentStatus.REVOKED


@pytest.mark.asyncio
async def test_document_expiry_tracking(tenant_a_id: uuid.UUID):
    """Proves get_expiring_soon returns documents expiring within the window."""
    await _seed_tenant(tenant_a_id, "Doc Expiry Tenant", "doc-exp")
    service = DocumentService()

    async with tenant_session(tenant_a_id) as session:
        # Expires in 10 days (within 30-day window)
        doc_soon = await service.register(
            session=session,
            tenant_id=tenant_a_id,
            document_type="CALIBRATION",
            reference_code="CAL-001",
            title="Dispenser Calibration Certificate",
            expires_at=date.today() + timedelta(days=10),
        )
        # Expires in 60 days (outside 30-day window)
        doc_later = await service.register(
            session=session,
            tenant_id=tenant_a_id,
            document_type="CALIBRATION",
            reference_code="CAL-002",
            title="Tank Calibration Certificate",
            expires_at=date.today() + timedelta(days=60),
        )

    async with tenant_session(tenant_a_id) as session:
        expiring = await service.get_expiring_soon(
            session=session,
            tenant_id=tenant_a_id,
            within_days=30,
        )
        expiring_ids = [d.id for d in expiring]
        assert doc_soon.id in expiring_ids
        assert doc_later.id not in expiring_ids


@pytest.mark.asyncio
async def test_document_rls_cross_tenant_isolation(tenant_a_id: uuid.UUID, tenant_b_id: uuid.UUID):
    """Proves Tenant B cannot read Tenant A's documents."""
    await _seed_tenant(tenant_a_id, "Doc RLS A", "doc-rls-a")
    await _seed_tenant(tenant_b_id, "Doc RLS B", "doc-rls-b")
    service = DocumentService()
    doc_id = None

    async with tenant_session(tenant_a_id) as session:
        doc = await service.register(
            session=session,
            tenant_id=tenant_a_id,
            document_type="CONTRACT",
            reference_code="CTR-001",
            title="Distributor Agreement",
        )
        doc_id = doc.id

    async with tenant_session(tenant_b_id) as session:
        res = await session.execute(
            select(Document).where(Document.id == doc_id)
        )
        assert res.scalar_one_or_none() is None, "Tenant B must NOT see Tenant A documents"
