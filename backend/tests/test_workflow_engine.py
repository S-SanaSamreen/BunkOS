"""Tests for Workflow and Approvals Engine (SRS §4.10, §6, §7 BR-02, BR-16, §14).

Verifies:
- Configurable workflow definitions, states, and transitions.
- Standard Shift lifecycle state machine execution.
- Disallowed state transitions fail with InvalidTransitionError.
- Permission enforcement on state transitions.
- Threshold-based approval rule enforcement (variance amount/volume limits).
- Append-only workflow history with DB immutability.
- Multi-tenant RLS isolation on workflow tables.
"""

from decimal import Decimal
import uuid
import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import selectinload

from app.core.database import tenant_session
from app.domains.platform.models import Tenant, TenantType
from app.domains.workflow.models import WorkflowHistory, WorkflowInstance
from app.domains.workflow.services import (
    ApprovalRequiredError,
    InvalidTransitionError,
    PermissionDeniedWorkflowError,
    WorkflowEngineService,
)


@pytest.fixture
async def workflow_env():
    """Sets up a tenant and standard shift workflow definition."""
    tenant_id = uuid.uuid4()
    service = WorkflowEngineService()

    async with tenant_session(tenant_id) as session:
        t = Tenant(id=tenant_id, name="Workflow Test Tenant", slug=f"wf-{tenant_id.hex[:6]}", tenant_type=TenantType.DEALER)
        session.add(t)
        await session.flush()

        defn = await service.setup_standard_shift_workflow(session, tenant_id)

    return {"tenant_id": tenant_id, "definition_id": defn.id}


@pytest.mark.asyncio
async def test_standard_shift_workflow_lifecycle(workflow_env):
    """Verifies complete valid progression of shift lifecycle through standard states."""
    tenant_id = workflow_env["tenant_id"]
    service = WorkflowEngineService()
    shift_entity_id = uuid.uuid4()
    actor_id = uuid.uuid4()

    full_permissions = {"shift:open", "shift:start", "shift:submit", "shift:verify", "shift:close"}

    async with tenant_session(tenant_id) as session:
        # 1. Start instance -> DRAFT
        instance = await service.start_instance(
            session=session,
            tenant_id=tenant_id,
            workflow_code="SHIFT_LIFECYCLE",
            entity_type="SHIFT",
            entity_id=shift_entity_id,
            actor_id=actor_id,
        )
        assert instance.current_state.code == "DRAFT"

        # 2. DRAFT -> OPEN
        instance = await service.transition(
            session=session,
            tenant_id=tenant_id,
            instance_id=instance.id,
            target_state_code="OPEN",
            actor_id=actor_id,
            actor_permissions=full_permissions,
            comments="Opening morning shift",
        )
        assert instance.current_state.code == "OPEN"

        # 3. OPEN -> IN_PROGRESS
        instance = await service.transition(
            session=session,
            tenant_id=tenant_id,
            instance_id=instance.id,
            target_state_code="IN_PROGRESS",
            actor_id=actor_id,
            actor_permissions=full_permissions,
            comments="Nozzle attendants actively dispensing",
        )
        assert instance.current_state.code == "IN_PROGRESS"

        # 4. IN_PROGRESS -> PENDING_VERIFICATION
        instance = await service.transition(
            session=session,
            tenant_id=tenant_id,
            instance_id=instance.id,
            target_state_code="PENDING_VERIFICATION",
            actor_id=actor_id,
            actor_permissions=full_permissions,
            comments="Dip reading and cash tally submitted",
        )
        assert instance.current_state.code == "PENDING_VERIFICATION"

        # 5. PENDING_VERIFICATION -> VERIFIED (normal variance within threshold)
        instance = await service.transition(
            session=session,
            tenant_id=tenant_id,
            instance_id=instance.id,
            target_state_code="VERIFIED",
            actor_id=actor_id,
            actor_permissions=full_permissions,
            context_values={"VARIANCE_AMOUNT": Decimal("150.00")},
            comments="Variance 150 INR within 500 INR limit",
        )
        assert instance.current_state.code == "VERIFIED"

        # 6. VERIFIED -> CLOSED (terminal state)
        instance = await service.transition(
            session=session,
            tenant_id=tenant_id,
            instance_id=instance.id,
            target_state_code="CLOSED",
            actor_id=actor_id,
            actor_permissions=full_permissions,
            comments="Shift closed and settled",
        )
        assert instance.current_state.code == "CLOSED"


@pytest.mark.asyncio
async def test_disallowed_transition_rejected(workflow_env):
    """Verifies attempting an illegal state skip (e.g. DRAFT -> CLOSED) raises InvalidTransitionError."""
    tenant_id = workflow_env["tenant_id"]
    service = WorkflowEngineService()
    shift_id = uuid.uuid4()

    async with tenant_session(tenant_id) as session:
        instance = await service.start_instance(
            session=session,
            tenant_id=tenant_id,
            workflow_code="SHIFT_LIFECYCLE",
            entity_type="SHIFT",
            entity_id=shift_id,
        )

        with pytest.raises(InvalidTransitionError) as exc_info:
            await service.transition(
                session=session,
                tenant_id=tenant_id,
                instance_id=instance.id,
                target_state_code="CLOSED",
                actor_permissions={"shift:close"},
            )
        assert "is not permitted" in str(exc_info.value)


@pytest.mark.asyncio
async def test_permission_enforcement_on_transition(workflow_env):
    """Verifies that transitions fail if the actor lacks the required permission."""
    tenant_id = workflow_env["tenant_id"]
    service = WorkflowEngineService()
    shift_id = uuid.uuid4()

    async with tenant_session(tenant_id) as session:
        instance = await service.start_instance(
            session=session,
            tenant_id=tenant_id,
            workflow_code="SHIFT_LIFECYCLE",
            entity_type="SHIFT",
            entity_id=shift_id,
        )

        # Actor has empty permissions; transition to OPEN requires shift:open
        with pytest.raises(PermissionDeniedWorkflowError) as exc_info:
            await service.transition(
                session=session,
                tenant_id=tenant_id,
                instance_id=instance.id,
                target_state_code="OPEN",
                actor_permissions=set(),
            )
        assert "shift:open" in str(exc_info.value)


@pytest.mark.asyncio
async def test_threshold_approval_rule_gate(workflow_env):
    """Verifies approval rule triggers when variance threshold is breached."""
    tenant_id = workflow_env["tenant_id"]
    service = WorkflowEngineService()
    shift_id = uuid.uuid4()

    permissions = {"shift:open", "shift:start", "shift:submit", "shift:verify"}

    async with tenant_session(tenant_id) as session:
        instance = await service.start_instance(
            session=session,
            tenant_id=tenant_id,
            workflow_code="SHIFT_LIFECYCLE",
            entity_type="SHIFT",
            entity_id=shift_id,
        )
        await service.transition(session, tenant_id, instance.id, "OPEN", actor_permissions=permissions)
        await service.transition(session, tenant_id, instance.id, "IN_PROGRESS", actor_permissions=permissions)
        await service.transition(session, tenant_id, instance.id, "PENDING_VERIFICATION", actor_permissions=permissions)

        # 1. Variance = 1,200 INR (exceeds threshold 500 INR). Actor is ATTENDANT without STATION_MANAGER role -> Rejected
        with pytest.raises(ApprovalRequiredError) as exc_info:
            await service.transition(
                session=session,
                tenant_id=tenant_id,
                instance_id=instance.id,
                target_state_code="VERIFIED",
                actor_permissions=permissions,
                actor_roles={"PUMP_ATTENDANT"},
                context_values={"VARIANCE_AMOUNT": Decimal("1200.00")},
            )
        assert "Requires approval from role 'STATION_MANAGER'" in str(exc_info.value)

        # 2. Same variance, but approver includes STATION_MANAGER -> Accepted
        verified_inst = await service.transition(
            session=session,
            tenant_id=tenant_id,
            instance_id=instance.id,
            target_state_code="VERIFIED",
            actor_permissions=permissions,
            actor_roles={"STATION_MANAGER"},
            context_values={"VARIANCE_AMOUNT": Decimal("1200.00")},
            comments="Manager override: cash shortage investigated and docked",
        )
        assert verified_inst.current_state.code == "VERIFIED"


@pytest.mark.asyncio
async def test_workflow_history_immutability(workflow_env):
    """Verifies workflow history is append-only and protected by DB immutability triggers."""
    tenant_id = workflow_env["tenant_id"]
    service = WorkflowEngineService()
    shift_id = uuid.uuid4()

    async with tenant_session(tenant_id) as session:
        instance = await service.start_instance(
            session=session,
            tenant_id=tenant_id,
            workflow_code="SHIFT_LIFECYCLE",
            entity_type="SHIFT",
            entity_id=shift_id,
        )

    # Attempt to UPDATE history entry
    with pytest.raises(Exception) as exc_update:
        async with tenant_session(tenant_id) as session:
            await session.execute(
                text("UPDATE workflow_history SET comments = 'tampered' WHERE instance_id = :inst_id"),
                {"inst_id": instance.id},
            )
    assert "immutable" in str(exc_update.value).lower() or "permission denied" in str(exc_update.value).lower()

    # Attempt to DELETE history entry
    with pytest.raises(Exception) as exc_del:
        async with tenant_session(tenant_id) as session:
            await session.execute(
                text("DELETE FROM workflow_history WHERE instance_id = :inst_id"),
                {"inst_id": instance.id},
            )
    assert "immutable" in str(exc_del.value).lower() or "permission denied" in str(exc_del.value).lower()


@pytest.mark.asyncio
async def test_workflow_rls_isolation(workflow_env):
    """Verifies that workflow instances are isolated across tenants by RLS."""
    tenant1_id = workflow_env["tenant_id"]
    tenant2_id = uuid.uuid4()
    service = WorkflowEngineService()
    shift_id = uuid.uuid4()

    # Seed Tenant 2
    async with tenant_session(tenant2_id) as s2:
        t2 = Tenant(id=tenant2_id, name="Other Dealer", slug=f"deal-{tenant2_id.hex[:6]}", tenant_type=TenantType.DEALER)
        s2.add(t2)

    instance_id = None
    async with tenant_session(tenant1_id) as s1:
        inst = await service.start_instance(
            session=s1,
            tenant_id=tenant1_id,
            workflow_code="SHIFT_LIFECYCLE",
            entity_type="SHIFT",
            entity_id=shift_id,
        )
        instance_id = inst.id

    # Tenant 2 attempts to query Tenant 1's workflow instance
    async with tenant_session(tenant2_id) as s2:
        res = await s2.execute(
            select(WorkflowInstance).where(WorkflowInstance.id == instance_id)
        )
        assert res.scalar_one_or_none() is None
