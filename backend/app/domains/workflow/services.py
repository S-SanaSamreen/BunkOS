"""Workflow and approvals engine domain service.

Implements SRS §4.10, §6, §7 (BR-02, BR-16), §14.
"""

from decimal import Decimal
import uuid
from typing import Any, Dict, List, Optional, Set

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.domains.workflow.models import (
    ApprovalRule,
    WorkflowDefinition,
    WorkflowHistory,
    WorkflowInstance,
    WorkflowState,
    WorkflowTransition,
)


class WorkflowError(Exception):
    """Base exception for workflow engine errors."""
    pass


class InvalidTransitionError(WorkflowError):
    """Raised when an illegal transition is attempted."""
    pass


class PermissionDeniedWorkflowError(WorkflowError):
    """Raised when the actor lacks the required permission for the transition."""
    pass


class ApprovalRequiredError(WorkflowError):
    """Raised when a threshold requires approval and the actor lacks the approval role."""
    pass


def _serialize_json_snapshot(data: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Recursively serializes Decimals and UUIDs for JSONB storage."""
    if not data:
        return data
    result = {}
    for k, v in data.items():
        if isinstance(v, Decimal):
            result[k] = str(v)
        elif isinstance(v, uuid.UUID):
            result[k] = str(v)
        elif isinstance(v, dict):
            result[k] = _serialize_json_snapshot(v)
        else:
            result[k] = v
    return result


class WorkflowEngineService:
    """Core domain service for managing workflows, state machines, and approval gates."""

    async def create_definition(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        code: str,
        name: str,
        description: Optional[str] = None,
    ) -> WorkflowDefinition:
        """Creates a workflow definition."""
        defn = WorkflowDefinition(
            tenant_id=tenant_id,
            code=code,
            name=name,
            description=description,
        )
        session.add(defn)
        await session.flush()
        return defn

    async def add_state(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        definition_id: uuid.UUID,
        code: str,
        name: str,
        is_initial: bool = False,
        is_terminal: bool = False,
    ) -> WorkflowState:
        """Adds a state to a workflow definition."""
        state = WorkflowState(
            workflow_definition_id=definition_id,
            tenant_id=tenant_id,
            code=code,
            name=name,
            is_initial=is_initial,
            is_terminal=is_terminal,
        )
        session.add(state)
        await session.flush()
        return state

    async def add_transition(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        definition_id: uuid.UUID,
        from_state_id: uuid.UUID,
        to_state_id: uuid.UUID,
        name: str,
        required_permission: Optional[str] = None,
        requires_approval: bool = False,
    ) -> WorkflowTransition:
        """Adds an allowed transition between two states."""
        trans = WorkflowTransition(
            workflow_definition_id=definition_id,
            tenant_id=tenant_id,
            from_state_id=from_state_id,
            to_state_id=to_state_id,
            name=name,
            required_permission=required_permission,
            requires_approval=requires_approval,
        )
        session.add(trans)
        await session.flush()
        return trans

    async def add_approval_rule(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        definition_id: uuid.UUID,
        rule_name: str,
        threshold_type: str,
        threshold_value: Decimal,
        approver_role_code: str,
    ) -> ApprovalRule:
        """Adds a threshold-based approval rule."""
        rule = ApprovalRule(
            workflow_definition_id=definition_id,
            tenant_id=tenant_id,
            rule_name=rule_name,
            threshold_type=threshold_type,
            threshold_value=threshold_value,
            approver_role_code=approver_role_code,
        )
        session.add(rule)
        await session.flush()
        return rule

    async def setup_standard_shift_workflow(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
    ) -> WorkflowDefinition:
        """Sets up standard SRS shift lifecycle state machine."""
        defn = await self.create_definition(
            session=session,
            tenant_id=tenant_id,
            code="SHIFT_LIFECYCLE",
            name="Retail Station Shift Lifecycle",
            description="Manages shift lifecycle: Draft -> Open -> In Progress -> Pending Verification -> Verified -> Closed",
        )

        # States
        draft = await self.add_state(session, tenant_id, defn.id, "DRAFT", "Draft", is_initial=True)
        open_state = await self.add_state(session, tenant_id, defn.id, "OPEN", "Open")
        in_progress = await self.add_state(session, tenant_id, defn.id, "IN_PROGRESS", "In Progress")
        pending_verif = await self.add_state(session, tenant_id, defn.id, "PENDING_VERIFICATION", "Pending Verification")
        verified = await self.add_state(session, tenant_id, defn.id, "VERIFIED", "Verified")
        closed = await self.add_state(session, tenant_id, defn.id, "CLOSED", "Closed", is_terminal=True)
        exception_state = await self.add_state(session, tenant_id, defn.id, "EXCEPTION", "Exception")
        cancelled = await self.add_state(session, tenant_id, defn.id, "CANCELLED", "Cancelled", is_terminal=True)

        # Transitions
        await self.add_transition(session, tenant_id, defn.id, draft.id, open_state.id, "Open Shift", required_permission="shift:open")
        await self.add_transition(session, tenant_id, defn.id, open_state.id, in_progress.id, "Start Shift", required_permission="shift:start")
        await self.add_transition(session, tenant_id, defn.id, in_progress.id, pending_verif.id, "Submit Shift", required_permission="shift:submit")
        await self.add_transition(session, tenant_id, defn.id, pending_verif.id, verified.id, "Verify Shift", required_permission="shift:verify", requires_approval=True)
        await self.add_transition(session, tenant_id, defn.id, verified.id, closed.id, "Close Shift", required_permission="shift:close")
        await self.add_transition(session, tenant_id, defn.id, in_progress.id, exception_state.id, "Flag Exception", required_permission="shift:flag_exception")
        await self.add_transition(session, tenant_id, defn.id, exception_state.id, in_progress.id, "Resolve Exception", required_permission="shift:resolve_exception")
        await self.add_transition(session, tenant_id, defn.id, draft.id, cancelled.id, "Cancel Shift", required_permission="shift:cancel")

        # Standard variance approval rule (e.g. variance > 500 INR requires Station Manager approval)
        await self.add_approval_rule(
            session=session,
            tenant_id=tenant_id,
            definition_id=defn.id,
            rule_name="High Cash Variance Approval",
            threshold_type="VARIANCE_AMOUNT",
            threshold_value=Decimal("500.00"),
            approver_role_code="STATION_MANAGER",
        )

        return defn

    async def start_instance(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        workflow_code: str,
        entity_type: str,
        entity_id: uuid.UUID,
        actor_id: Optional[uuid.UUID] = None,
    ) -> WorkflowInstance:
        """Starts a new workflow instance in its initial state."""
        stmt = (
            select(WorkflowDefinition)
            .options(selectinload(WorkflowDefinition.states))
            .where(
                WorkflowDefinition.code == workflow_code,
                WorkflowDefinition.tenant_id == tenant_id,
                WorkflowDefinition.is_active == True,
            )
        )
        res = await session.execute(stmt)
        defn = res.scalar_one_or_none()
        if not defn:
            raise WorkflowError(f"Active workflow definition '{workflow_code}' not found")

        initial_state = next((s for s in defn.states if s.is_initial), None)
        if not initial_state:
            raise WorkflowError(f"Workflow '{workflow_code}' has no initial state defined")

        instance = WorkflowInstance(
            workflow_definition_id=defn.id,
            tenant_id=tenant_id,
            current_state_id=initial_state.id,
            current_state=initial_state,
            definition=defn,
            entity_type=entity_type,
            entity_id=entity_id,
            created_by=actor_id,
        )
        session.add(instance)
        await session.flush()

        history_entry = WorkflowHistory(
            instance_id=instance.id,
            tenant_id=tenant_id,
            from_state_id=None,
            to_state_id=initial_state.id,
            actor_id=actor_id,
            comments="Workflow instance initialized",
        )
        session.add(history_entry)
        await session.flush()

        return instance

    async def transition(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        instance_id: uuid.UUID,
        target_state_code: str,
        actor_id: Optional[uuid.UUID] = None,
        actor_permissions: Optional[Set[str]] = None,
        actor_roles: Optional[Set[str]] = None,
        context_values: Optional[Dict[str, Any]] = None,
        comments: Optional[str] = None,
    ) -> WorkflowInstance:
        """Executes a validated state transition with guard and approval checks."""
        permissions = actor_permissions or set()
        roles = actor_roles or set()
        context = context_values or {}

        stmt = (
            select(WorkflowInstance)
            .options(
                selectinload(WorkflowInstance.current_state),
                selectinload(WorkflowInstance.definition).selectinload(WorkflowDefinition.states),
                selectinload(WorkflowInstance.definition).selectinload(WorkflowDefinition.transitions),
                selectinload(WorkflowInstance.definition).selectinload(WorkflowDefinition.approval_rules),
            )
            .where(
                WorkflowInstance.id == instance_id,
                WorkflowInstance.tenant_id == tenant_id,
            )
        )
        res = await session.execute(stmt)
        instance = res.scalar_one_or_none()
        if not instance:
            raise WorkflowError(f"Workflow instance {instance_id} not found")

        current_state = instance.current_state
        if current_state.is_terminal:
            raise InvalidTransitionError(f"Cannot transition from terminal state '{current_state.code}'")

        # Find target state
        target_state = next((s for s in instance.definition.states if s.code == target_state_code), None)
        if not target_state:
            raise InvalidTransitionError(f"Target state '{target_state_code}' does not exist in workflow")

        # Find valid transition
        trans = next(
            (
                t for t in instance.definition.transitions
                if t.from_state_id == current_state.id and t.to_state_id == target_state.id
            ),
            None,
        )
        if not trans:
            raise InvalidTransitionError(
                f"Transition from '{current_state.code}' to '{target_state_code}' is not permitted"
            )

        # Check required permission
        if trans.required_permission and trans.required_permission not in permissions:
            raise PermissionDeniedWorkflowError(
                f"Actor lacks required permission '{trans.required_permission}' for this transition"
            )

        # Check approval rules if transition requires approval
        if trans.requires_approval:
            for rule in instance.definition.approval_rules:
                if not rule.is_active:
                    continue
                if rule.threshold_type in context:
                    val = Decimal(str(context[rule.threshold_type]))
                    if abs(val) > rule.threshold_value:
                        if rule.approver_role_code not in roles:
                            raise ApprovalRequiredError(
                                f"Transition exceeds threshold {rule.threshold_type}={val} (limit {rule.threshold_value}). "
                                f"Requires approval from role '{rule.approver_role_code}'."
                            )

        # Execute transition
        from_state_id = current_state.id
        instance.current_state_id = target_state.id
        instance.current_state = target_state

        history_entry = WorkflowHistory(
            instance_id=instance.id,
            tenant_id=tenant_id,
            from_state_id=from_state_id,
            to_state_id=target_state.id,
            actor_id=actor_id,
            comments=comments,
            metadata_snapshot=_serialize_json_snapshot(context),
        )
        session.add(history_entry)
        await session.flush()

        return instance
