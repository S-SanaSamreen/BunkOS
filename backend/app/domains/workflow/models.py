"""Workflow and approvals engine models.

Implements SRS §4.10, §6, §7 (BR-02, BR-16), §14:
- Configurable workflow definitions, states, transitions
- State machine instances and append-only transition history
- Approval rules with threshold evaluation and role gates.
"""

from decimal import Decimal
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class WorkflowDefinition(Base):
    """Workflow blueprint defining states and allowed transitions for an entity type."""

    __tablename__ = "workflow_definitions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    states: Mapped[List["WorkflowState"]] = relationship("WorkflowState", back_populates="definition", cascade="all, delete-orphan")
    transitions: Mapped[List["WorkflowTransition"]] = relationship("WorkflowTransition", back_populates="definition", cascade="all, delete-orphan")
    approval_rules: Mapped[List["ApprovalRule"]] = relationship("ApprovalRule", back_populates="definition", cascade="all, delete-orphan")


class WorkflowState(Base):
    """A discrete state within a workflow definition."""

    __tablename__ = "workflow_states"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workflow_definition_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("workflow_definitions.id", ondelete="CASCADE"), nullable=False, index=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    is_initial: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_terminal: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    definition: Mapped["WorkflowDefinition"] = relationship("WorkflowDefinition", back_populates="states")


class WorkflowTransition(Base):
    """An allowed transition from one state to another, optionally gated by permissions or approvals."""

    __tablename__ = "workflow_transitions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workflow_definition_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("workflow_definitions.id", ondelete="CASCADE"), nullable=False, index=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    from_state_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("workflow_states.id", ondelete="CASCADE"), nullable=False, index=True)
    to_state_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("workflow_states.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    required_permission: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    definition: Mapped["WorkflowDefinition"] = relationship("WorkflowDefinition", back_populates="transitions")
    from_state: Mapped["WorkflowState"] = relationship("WorkflowState", foreign_keys=[from_state_id])
    to_state: Mapped["WorkflowState"] = relationship("WorkflowState", foreign_keys=[to_state_id])


class ApprovalRule(Base):
    """Rule determining when an approval gate is triggered based on thresholds."""

    __tablename__ = "approval_rules"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workflow_definition_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("workflow_definitions.id", ondelete="CASCADE"), nullable=False, index=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    rule_name: Mapped[str] = mapped_column(String(100), nullable=False)
    threshold_type: Mapped[str] = mapped_column(String(50), nullable=False)  # e.g. "VARIANCE_AMOUNT", "VARIANCE_VOLUME"
    threshold_value: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    approver_role_code: Mapped[str] = mapped_column(String(50), nullable=False)  # e.g. "STATION_MANAGER", "DEALER_OWNER"
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    definition: Mapped["WorkflowDefinition"] = relationship("WorkflowDefinition", back_populates="approval_rules")


class WorkflowInstance(Base):
    """A runtime instance of a workflow attached to a specific domain entity."""

    __tablename__ = "workflow_instances"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workflow_definition_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("workflow_definitions.id", ondelete="CASCADE"), nullable=False, index=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    current_state_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("workflow_states.id", ondelete="CASCADE"), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)  # e.g. "SHIFT", "SETTLEMENT"
    entity_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)

    definition: Mapped["WorkflowDefinition"] = relationship("WorkflowDefinition")
    current_state: Mapped["WorkflowState"] = relationship("WorkflowState")
    history: Mapped[List["WorkflowHistory"]] = relationship("WorkflowHistory", back_populates="instance", cascade="all, delete-orphan")


class WorkflowHistory(Base):
    """Append-only audit trail of transitions undergone by a workflow instance."""

    __tablename__ = "workflow_history"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    instance_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("workflow_instances.id", ondelete="CASCADE"), nullable=False, index=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    from_state_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("workflow_states.id"), nullable=True)
    to_state_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("workflow_states.id"), nullable=False)
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    comments: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata_snapshot: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    instance: Mapped["WorkflowInstance"] = relationship("WorkflowInstance", back_populates="history")
    from_state: Mapped[Optional["WorkflowState"]] = relationship("WorkflowState", foreign_keys=[from_state_id])
    to_state: Mapped["WorkflowState"] = relationship("WorkflowState", foreign_keys=[to_state_id])
