"""Audit event and document domain services.

Implements SRS §5.15 (PLT-05, PLT-06), §7 (BR-01, BR-02, BR-06, BR-18).
"""

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.audit.models import AuditEvent, AuditSeverity, Document, DocumentStatus


def _safe_json(data: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Recursively coerce non-JSON-serializable types for JSONB storage."""
    if data is None:
        return None
    result = {}
    for k, v in data.items():
        if isinstance(v, (Decimal, uuid.UUID)):
            result[k] = str(v)
        elif isinstance(v, (datetime, date)):
            result[k] = v.isoformat()
        elif isinstance(v, dict):
            result[k] = _safe_json(v)
        else:
            result[k] = v
    return result


class AuditService:
    """Records append-only audit events for high-impact actions (SRS BR-01, BR-02, BR-06, BR-18)."""

    async def record(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        action_code: str,
        entity_type: str,
        entity_id: Optional[uuid.UUID] = None,
        actor_id: Optional[uuid.UUID] = None,
        actor_email: Optional[str] = None,
        severity: AuditSeverity = AuditSeverity.INFO,
        before_state: Optional[Dict[str, Any]] = None,
        after_state: Optional[Dict[str, Any]] = None,
        description: Optional[str] = None,
        ip_address: Optional[str] = None,
        correlation_id: Optional[str] = None,
    ) -> AuditEvent:
        event = AuditEvent(
            tenant_id=tenant_id,
            actor_id=actor_id,
            actor_email=actor_email,
            action_code=action_code,
            entity_type=entity_type,
            entity_id=entity_id,
            severity=severity,
            before_state=_safe_json(before_state),
            after_state=_safe_json(after_state),
            description=description,
            ip_address=ip_address,
            correlation_id=correlation_id,
        )
        session.add(event)
        await session.flush()
        return event

    async def get_entity_history(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        entity_type: str,
        entity_id: uuid.UUID,
    ) -> List[AuditEvent]:
        result = await session.execute(
            select(AuditEvent)
            .where(
                AuditEvent.tenant_id == tenant_id,
                AuditEvent.entity_type == entity_type,
                AuditEvent.entity_id == entity_id,
            )
            .order_by(AuditEvent.created_at)
        )
        return list(result.scalars().all())


class DocumentService:
    """Manages document metadata with versioning, expiry tracking and tenant-scoped access."""

    async def register(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        document_type: str,
        reference_code: str,
        title: str,
        uploaded_by: Optional[uuid.UUID] = None,
        entity_type: Optional[str] = None,
        entity_id: Optional[uuid.UUID] = None,
        storage_path: Optional[str] = None,
        mime_type: Optional[str] = None,
        file_size_bytes: Optional[int] = None,
        valid_from: Optional[date] = None,
        expires_at: Optional[date] = None,
    ) -> Document:
        """Register a new document at version 1. Supersedes any prior active version."""
        # Supersede existing active version for same reference_code + document_type
        await session.execute(
            update(Document)
            .where(
                Document.tenant_id == tenant_id,
                Document.document_type == document_type,
                Document.reference_code == reference_code,
                Document.status == DocumentStatus.ACTIVE,
            )
            .values(status=DocumentStatus.SUPERSEDED)
        )

        # Determine next version number
        res = await session.execute(
            select(Document)
            .where(
                Document.tenant_id == tenant_id,
                Document.document_type == document_type,
                Document.reference_code == reference_code,
            )
            .order_by(Document.version_number.desc())
            .limit(1)
        )
        prior = res.scalar_one_or_none()
        next_version = (prior.version_number + 1) if prior else 1

        doc = Document(
            tenant_id=tenant_id,
            document_type=document_type,
            reference_code=reference_code,
            title=title,
            version_number=next_version,
            status=DocumentStatus.ACTIVE,
            entity_type=entity_type,
            entity_id=entity_id,
            storage_path=storage_path,
            mime_type=mime_type,
            file_size_bytes=file_size_bytes,
            valid_from=valid_from,
            expires_at=expires_at,
            uploaded_by=uploaded_by,
        )
        session.add(doc)
        await session.flush()
        return doc

    async def revoke(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        document_id: uuid.UUID,
    ) -> Document:
        """Revoke a document, preventing further access."""
        res = await session.execute(
            select(Document).where(
                Document.id == document_id,
                Document.tenant_id == tenant_id,
            )
        )
        doc = res.scalar_one_or_none()
        if not doc:
            raise ValueError(f"Document {document_id} not found")
        doc.status = DocumentStatus.REVOKED
        await session.flush()
        return doc

    async def get_expiring_soon(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        within_days: int = 30,
    ) -> List[Document]:
        """Return active documents expiring within the given number of days."""
        today = date.today()
        from datetime import timedelta
        cutoff = today + timedelta(days=within_days)
        result = await session.execute(
            select(Document).where(
                Document.tenant_id == tenant_id,
                Document.status == DocumentStatus.ACTIVE,
                Document.expires_at.is_not(None),
                Document.expires_at <= cutoff,
                Document.expires_at >= today,
            )
        )
        return list(result.scalars().all())

    async def mark_expiry_notified(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        document_id: uuid.UUID,
    ) -> None:
        await session.execute(
            update(Document)
            .where(Document.id == document_id, Document.tenant_id == tenant_id)
            .values(expiry_notified=True)
        )
