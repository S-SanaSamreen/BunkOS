"""Automated tests for Identity, Authentication and Scoped Authorization (SRS §2.2, §2.3, §6, AC-13).

Verifies:
- Argon2id password hashing and constant-time verification.
- Session creation and JWT access token verification.
- Refresh token rotation and single-use enforcement.
- Instant session revocation on logout.
- Tenant context switching and boundary protection.
- SRS AC-13: Pump Attendant attempting enterprise or pricing actions is rejected with HTTP 403.
"""

import uuid
from httpx import AsyncClient
import pytest
from sqlalchemy import select

from app.core.config import settings
from app.core.database import tenant_session
from app.core.security import hash_password, verify_password
from app.domains.platform.auth_service import AuthService
from app.domains.platform.models import (
    Permission,
    Role,
    RoleAssignment,
    RolePermission,
    Tenant,
    TenantStatus,
    TenantType,
    User,
)


@pytest.fixture
def test_tenant_id() -> uuid.UUID:
    return uuid.uuid4()


@pytest.fixture
def other_tenant_id() -> uuid.UUID:
    return uuid.uuid4()


def test_argon2id_password_hashing():
    """Proves Argon2id password hashing meets RFC 9106 standards."""
    password = "SuperSecurePassword123!"
    hashed = hash_password(password)

    assert hashed.startswith("$argon2id$")
    assert verify_password(password, hashed) is True
    assert verify_password("WrongPassword!", hashed) is False


@pytest.mark.asyncio
async def test_login_and_session_lifecycle(async_client: AsyncClient, test_tenant_id: uuid.UUID):
    """Proves authentication, token issuance, session tracking, and revocation."""
    email = f"user-{test_tenant_id.hex[:6]}@example.com"
    password = "ValidPassword123!"

    # 1. Seed Tenant, User, Role and RoleAssignment
    async with tenant_session(test_tenant_id) as session:
        session.add(Tenant(id=test_tenant_id, name="Test OMC", slug=f"omc-{test_tenant_id.hex[:6]}", tenant_type=TenantType.OMC))
        await session.flush()

        auth_service = AuthService(session)
        user = await auth_service.create_user(email=email, password=password, full_name="Test Operator")
        role_id = uuid.uuid4()
        session.add(Role(id=role_id, tenant_id=test_tenant_id, code="OPERATOR", name="Operator"))
        await session.flush()

        session.add(RoleAssignment(user_id=user.id, role_id=role_id, tenant_id=test_tenant_id))

    # 2. Login with valid credentials
    login_resp = await async_client.post(
        f"{settings.API_V1_STR}/auth/login",
        json={"email": email, "password": password, "tenant_id": str(test_tenant_id)},
    )
    assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
    token_data = login_resp.json()
    access_token = token_data["access_token"]
    refresh_token = token_data["refresh_token"]

    # 3. Access protected /me endpoint
    me_resp = await async_client.get(
        f"{settings.API_V1_STR}/auth/me",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert me_resp.status_code == 200
    me_data = me_resp.json()
    assert me_data["email"] == email

    # 4. Refresh token rotation
    refresh_resp = await async_client.post(
        f"{settings.API_V1_STR}/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert refresh_resp.status_code == 200
    rotated_data = refresh_resp.json()
    new_access_token = rotated_data["access_token"]
    new_refresh_token = rotated_data["refresh_token"]
    assert new_refresh_token != refresh_token

    # 5. Old refresh token reuse should be blocked
    old_refresh_resp = await async_client.post(
        f"{settings.API_V1_STR}/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert old_refresh_resp.status_code == 401

    # 6. Logout (Revoke session)
    logout_resp = await async_client.post(
        f"{settings.API_V1_STR}/auth/logout",
        headers={"Authorization": f"Bearer {new_access_token}"},
    )
    assert logout_resp.status_code == 204

    # 7. Post-logout access with revoked token is denied
    revoked_resp = await async_client.get(
        f"{settings.API_V1_STR}/auth/me",
        headers={"Authorization": f"Bearer {new_access_token}"},
    )
    assert revoked_resp.status_code == 401


@pytest.mark.asyncio
async def test_srs_ac13_attendant_privilege_escalation_denied(
    async_client: AsyncClient,
    test_tenant_id: uuid.UUID,
):
    """Verifies SRS AC-13:

    Given a Pump Attendant account, when it requests enterprise, pricing or
    configuration APIs, then the API rejects the request (403 Forbidden).
    """
    attendant_email = f"attendant-{test_tenant_id.hex[:6]}@example.com"
    admin_email = f"admin-{test_tenant_id.hex[:6]}@example.com"
    password = "SecurePassword123!"

    async with tenant_session(test_tenant_id) as session:
        # 1. Tenant
        session.add(Tenant(id=test_tenant_id, name="Retail OMC", slug=f"ret-{test_tenant_id.hex[:6]}", tenant_type=TenantType.OMC))
        await session.flush()

        # 2. Permissions (get or create to ensure idempotent test runs)
        async def get_or_create_perm(code: str, name: str, domain: str) -> Permission:
            res = await session.execute(select(Permission).where(Permission.code == code))
            p = res.scalar_one_or_none()
            if not p:
                p = Permission(id=uuid.uuid4(), code=code, name=name, domain=domain)
                session.add(p)
                await session.flush()
            return p

        p_shift = await get_or_create_perm("station:shift:enter", "Enter Shift", "station")
        p_ent = await get_or_create_perm("enterprise:config:manage", "Manage Enterprise Config", "enterprise")
        p_price = await get_or_create_perm("pricing:price:manage", "Manage Prices", "pricing")

        # 3. Roles
        attendant_role = Role(id=uuid.uuid4(), tenant_id=test_tenant_id, code="PUMP_ATTENDANT", name="Pump Attendant")
        admin_role = Role(id=uuid.uuid4(), tenant_id=test_tenant_id, code="ENTERPRISE_ADMIN", name="Enterprise Admin")
        session.add_all([attendant_role, admin_role])
        await session.flush()

        # Role Permissions: Attendant gets ONLY shift reading
        session.add(RolePermission(role_id=attendant_role.id, permission_id=p_shift.id))
        # Admin gets Enterprise Config and Pricing
        session.add(RolePermission(role_id=admin_role.id, permission_id=p_ent.id))
        session.add(RolePermission(role_id=admin_role.id, permission_id=p_price.id))
        await session.flush()

        # 4. Users
        auth_service = AuthService(session)
        attendant_user = await auth_service.create_user(email=attendant_email, password=password, full_name="Ramesh Kumar")
        admin_user = await auth_service.create_user(email=admin_email, password=password, full_name="Priya Sharma")

        # 5. Role Assignments
        session.add(RoleAssignment(user_id=attendant_user.id, role_id=attendant_role.id, tenant_id=test_tenant_id))
        session.add(RoleAssignment(user_id=admin_user.id, role_id=admin_role.id, tenant_id=test_tenant_id))

    # Log in as Pump Attendant
    login_attendant = await async_client.post(
        f"{settings.API_V1_STR}/auth/login",
        json={"email": attendant_email, "password": password, "tenant_id": str(test_tenant_id)},
    )
    assert login_attendant.status_code == 200, f"Login failed: {login_attendant.text}"
    attendant_token = login_attendant.json()["access_token"]
    attendant_headers = {"Authorization": f"Bearer {attendant_token}"}

    # Log in as Enterprise Admin
    login_admin = await async_client.post(
        f"{settings.API_V1_STR}/auth/login",
        json={"email": admin_email, "password": password, "tenant_id": str(test_tenant_id)},
    )
    assert login_admin.status_code == 200, f"Admin login failed: {login_admin.text}"
    admin_token = login_admin.json()["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # AC-13 Test Case 1: Attendant performs permitted attendant action -> HTTP 200 OK
    resp_shift = await async_client.get(f"{settings.API_V1_STR}/test/attendant-action", headers=attendant_headers)
    assert resp_shift.status_code == 200

    # AC-13 Test Case 2: Attendant attempts Enterprise Config -> HTTP 403 FORBIDDEN
    resp_ent_blocked = await async_client.get(f"{settings.API_V1_STR}/test/enterprise-config", headers=attendant_headers)
    assert resp_ent_blocked.status_code == 403
    assert "station:shift:enter" not in resp_ent_blocked.json()["detail"]

    # AC-13 Test Case 3: Attendant attempts Pricing Revision -> HTTP 403 FORBIDDEN
    resp_price_blocked = await async_client.get(f"{settings.API_V1_STR}/test/pricing-action", headers=attendant_headers)
    assert resp_price_blocked.status_code == 403

    # AC-13 Test Case 4: Enterprise Admin accesses Enterprise Config -> HTTP 200 OK
    resp_admin_ent = await async_client.get(f"{settings.API_V1_STR}/test/enterprise-config", headers=admin_headers)
    assert resp_admin_ent.status_code == 200


@pytest.mark.asyncio
async def test_tenant_context_switching(
    async_client: AsyncClient,
    test_tenant_id: uuid.UUID,
    other_tenant_id: uuid.UUID,
):
    """Proves tenant context switching is granted only when an explicit role assignment exists."""
    unauthorized_tenant_id = uuid.uuid4()
    email = f"multi-{test_tenant_id.hex[:6]}@example.com"
    password = "MultiTenantPassword123!"

    # Seed Tenant 1
    async with tenant_session(test_tenant_id) as session:
        session.add(Tenant(id=test_tenant_id, name="Tenant 1", slug=f"t1-{test_tenant_id.hex[:6]}", tenant_type=TenantType.OMC))

    # Seed Tenant 2
    async with tenant_session(other_tenant_id) as session:
        session.add(Tenant(id=other_tenant_id, name="Tenant 2", slug=f"t2-{other_tenant_id.hex[:6]}", tenant_type=TenantType.MAIN_DISTRIBUTOR))

    # Seed Unauthorized Tenant 3
    async with tenant_session(unauthorized_tenant_id) as session:
        session.add(Tenant(id=unauthorized_tenant_id, name="Tenant 3", slug=f"t3-{unauthorized_tenant_id.hex[:6]}", tenant_type=TenantType.DEALER))

    # Seed User and assignments
    async with tenant_session(test_tenant_id) as session:
        auth_service = AuthService(session)
        user = await auth_service.create_user(email=email, password=password, full_name="Multi Context User")
        role_1 = Role(id=uuid.uuid4(), tenant_id=test_tenant_id, code="AUDITOR_1", name="Auditor 1")
        session.add(role_1)
        await session.flush()
        session.add(RoleAssignment(user_id=user.id, role_id=role_1.id, tenant_id=test_tenant_id))

    async with tenant_session(other_tenant_id) as session:
        role_2 = Role(id=uuid.uuid4(), tenant_id=other_tenant_id, code="AUDITOR_2", name="Auditor 2")
        session.add(role_2)
        await session.flush()
        session.add(RoleAssignment(user_id=user.id, role_id=role_2.id, tenant_id=other_tenant_id))

    # 1. Login in Tenant 1
    login_resp = await async_client.post(
        f"{settings.API_V1_STR}/auth/login",
        json={"email": email, "password": password, "tenant_id": str(test_tenant_id)},
    )
    assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Switch context to authorized Tenant 2 -> HTTP 200 OK
    switch_resp = await async_client.post(
        f"{settings.API_V1_STR}/auth/switch-context",
        json={"target_tenant_id": str(other_tenant_id)},
        headers=headers,
    )
    assert switch_resp.status_code == 200
    new_token = switch_resp.json()["access_token"]
    assert switch_resp.json()["active_tenant_id"] == str(other_tenant_id)

    # 3. Switch context to unauthorized Tenant 3 -> HTTP 403 FORBIDDEN
    unauthorized_switch_resp = await async_client.post(
        f"{settings.API_V1_STR}/auth/switch-context",
        json={"target_tenant_id": str(unauthorized_tenant_id)},
        headers={"Authorization": f"Bearer {new_token}"},
    )
    assert unauthorized_switch_resp.status_code == 403
