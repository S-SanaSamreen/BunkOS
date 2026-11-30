"""Sprint 1 security tests — GAP-27, GAP-28, GAP-29, GAP-32.

Covers:
- Login throttling and account lockout (GAP-28)
- Password reset flow (GAP-27)
- TOTP MFA setup, enable and verify (GAP-29)
- Permission-boundary tests: wrong role, unauthenticated, wrong tenant (GAP-32)
"""

import uuid
import pytest
from httpx import AsyncClient

from app.core.config import settings
from app.core.database import tenant_session
from app.domains.platform.auth_service import AuthService, MAX_FAILED_ATTEMPTS, LOCKOUT_MINUTES
from app.domains.platform.models import (
    Permission, Role, RoleAssignment, RolePermission, Tenant, TenantType, User,
)


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def t1() -> uuid.UUID:
    return uuid.uuid4()


@pytest.fixture
def t2() -> uuid.UUID:
    return uuid.uuid4()


async def _seed_user(tenant_id: uuid.UUID, email: str, password: str, perms: list[str]) -> None:
    """Seed a tenant, user, role and permissions in one transaction."""
    async with tenant_session(tenant_id) as session:
        session.add(Tenant(
            id=tenant_id,
            name=f"Tenant-{tenant_id.hex[:6]}",
            slug=f"t-{tenant_id.hex[:6]}",
            tenant_type=TenantType.OMC,
        ))
        await session.flush()

        auth = AuthService(session)
        user = await auth.create_user(email=email, password=password, full_name="Test User")

        role = Role(id=uuid.uuid4(), tenant_id=tenant_id, code=f"role-{tenant_id.hex[:6]}", name="Test Role")
        session.add(role)
        await session.flush()

        for code in perms:
            from sqlalchemy import select
            res = await session.execute(select(Permission).where(Permission.code == code))
            perm = res.scalar_one_or_none()
            if not perm:
                perm = Permission(id=uuid.uuid4(), code=code, name=code, domain=code.split(":")[0])
                session.add(perm)
                await session.flush()
            session.add(RolePermission(role_id=role.id, permission_id=perm.id))

        session.add(RoleAssignment(user_id=user.id, role_id=role.id, tenant_id=tenant_id))


# ── GAP-28: Login throttling and lockout ─────────────────────────────────────

@pytest.mark.asyncio
async def test_login_lockout_after_max_attempts(async_client: AsyncClient, t1: uuid.UUID):
    """After MAX_FAILED_ATTEMPTS wrong passwords the account is locked."""
    email = f"lockout-{t1.hex[:6]}@test.com"
    password = "CorrectPass123!"
    await _seed_user(t1, email, password, ["station:shift:enter"])

    for _ in range(MAX_FAILED_ATTEMPTS):
        resp = await async_client.post(
            f"{settings.API_V1_STR}/auth/login",
            json={"email": email, "password": "WrongPass!", "tenant_id": str(t1)},
        )
        assert resp.status_code == 401

    # Correct password now also blocked
    resp = await async_client.post(
        f"{settings.API_V1_STR}/auth/login",
        json={"email": email, "password": password, "tenant_id": str(t1)},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_failed_attempts_reset_on_success(async_client: AsyncClient, t1: uuid.UUID):
    """A successful login resets the failed attempt counter."""
    email = f"reset-ctr-{t1.hex[:6]}@test.com"
    password = "CorrectPass123!"
    await _seed_user(t1, email, password, ["station:shift:enter"])

    # Fail once
    await async_client.post(
        f"{settings.API_V1_STR}/auth/login",
        json={"email": email, "password": "Wrong!", "tenant_id": str(t1)},
    )

    # Succeed — counter resets
    resp = await async_client.post(
        f"{settings.API_V1_STR}/auth/login",
        json={"email": email, "password": password, "tenant_id": str(t1)},
    )
    assert resp.status_code == 200

    # Verify counter is 0 in DB
    async with tenant_session(t1) as session:
        from sqlalchemy import select
        res = await session.execute(select(User).where(User.email == email))
        user = res.scalar_one()
        assert user.failed_login_attempts == 0
        assert user.locked_until is None


# ── GAP-27: Password reset ────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_password_reset_flow(async_client: AsyncClient, t1: uuid.UUID):
    """Full password reset: request token -> use token -> login with new password."""
    email = f"pwreset-{t1.hex[:6]}@test.com"
    old_password = "OldPass123!"
    new_password = "NewPass456!"
    await _seed_user(t1, email, old_password, ["station:shift:enter"])

    # Request reset token
    resp = await async_client.post(
        f"{settings.API_V1_STR}/auth/forgot-password",
        json={"email": email},
    )
    assert resp.status_code == 202
    raw_token = resp.json()["_dev_token"]
    assert raw_token is not None

    # Use token to reset password
    resp = await async_client.post(
        f"{settings.API_V1_STR}/auth/reset-password",
        json={"token": raw_token, "new_password": new_password},
    )
    assert resp.status_code == 200

    # Old password no longer works
    resp = await async_client.post(
        f"{settings.API_V1_STR}/auth/login",
        json={"email": email, "password": old_password, "tenant_id": str(t1)},
    )
    assert resp.status_code == 401

    # New password works
    resp = await async_client.post(
        f"{settings.API_V1_STR}/auth/login",
        json={"email": email, "password": new_password, "tenant_id": str(t1)},
    )
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_reset_token_single_use(async_client: AsyncClient, t1: uuid.UUID):
    """A reset token cannot be used twice."""
    email = f"singleuse-{t1.hex[:6]}@test.com"
    await _seed_user(t1, email, "Pass123!", [])

    resp = await async_client.post(
        f"{settings.API_V1_STR}/auth/forgot-password", json={"email": email}
    )
    raw_token = resp.json()["_dev_token"]

    await async_client.post(
        f"{settings.API_V1_STR}/auth/reset-password",
        json={"token": raw_token, "new_password": "NewPass1!"},
    )
    # Second use must fail
    resp = await async_client.post(
        f"{settings.API_V1_STR}/auth/reset-password",
        json={"token": raw_token, "new_password": "NewPass2!"},
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_reset_unknown_email_returns_202(async_client: AsyncClient):
    """Unknown email still returns 202 to prevent user enumeration."""
    resp = await async_client.post(
        f"{settings.API_V1_STR}/auth/forgot-password",
        json={"email": "nobody@nowhere.com"},
    )
    assert resp.status_code == 202


# ── GAP-29: TOTP MFA ──────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_mfa_setup_and_enable(async_client: AsyncClient, t1: uuid.UUID):
    """User can set up MFA, get a provisioning URI, and enable it with a valid TOTP code."""
    import pyotp
    email = f"mfa-{t1.hex[:6]}@test.com"
    password = "MfaPass123!"
    await _seed_user(t1, email, password, ["station:shift:enter"])

    # Login
    login = await async_client.post(
        f"{settings.API_V1_STR}/auth/login",
        json={"email": email, "password": password, "tenant_id": str(t1)},
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    # Setup MFA
    setup = await async_client.post(f"{settings.API_V1_STR}/auth/mfa/setup", headers=headers)
    assert setup.status_code == 200
    uri = setup.json()["provisioning_uri"]
    assert "BunkOS" in uri

    # Extract secret from URI and generate valid TOTP code
    secret = pyotp.parse_uri(uri).secret
    totp_code = pyotp.TOTP(secret).now()

    # Enable MFA
    enable = await async_client.post(
        f"{settings.API_V1_STR}/auth/mfa/enable",
        json={"totp_code": totp_code},
        headers=headers,
    )
    assert enable.status_code == 200

    # Verify mfa_enabled in DB
    async with tenant_session(t1) as session:
        from sqlalchemy import select
        res = await session.execute(select(User).where(User.email == email))
        user = res.scalar_one()
        assert user.mfa_enabled is True


@pytest.mark.asyncio
async def test_mfa_enable_rejects_wrong_code(async_client: AsyncClient, t1: uuid.UUID):
    """Enabling MFA with a wrong TOTP code returns 400."""
    email = f"mfa-bad-{t1.hex[:6]}@test.com"
    password = "MfaPass123!"
    await _seed_user(t1, email, password, ["station:shift:enter"])

    login = await async_client.post(
        f"{settings.API_V1_STR}/auth/login",
        json={"email": email, "password": password, "tenant_id": str(t1)},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    await async_client.post(f"{settings.API_V1_STR}/auth/mfa/setup", headers=headers)

    resp = await async_client.post(
        f"{settings.API_V1_STR}/auth/mfa/enable",
        json={"totp_code": "000000"},
        headers=headers,
    )
    assert resp.status_code == 400


# ── GAP-32: Permission-boundary tests ────────────────────────────────────────

@pytest.mark.asyncio
async def test_unauthenticated_request_rejected(async_client: AsyncClient):
    """No token -> 401 or 403 on any protected endpoint."""
    resp = await async_client.get(f"{settings.API_V1_STR}/auth/me")
    assert resp.status_code in (401, 403)


@pytest.mark.asyncio
async def test_wrong_role_rejected(async_client: AsyncClient, t1: uuid.UUID):
    """User with only station:shift:enter cannot access enterprise:config:manage."""
    email = f"wrongrole-{t1.hex[:6]}@test.com"
    password = "Pass123!"
    await _seed_user(t1, email, password, ["station:shift:enter"])

    login = await async_client.post(
        f"{settings.API_V1_STR}/auth/login",
        json={"email": email, "password": password, "tenant_id": str(t1)},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    resp = await async_client.get(f"{settings.API_V1_STR}/test/enterprise-config", headers=headers)
    assert resp.status_code == 403

    resp = await async_client.get(f"{settings.API_V1_STR}/test/pricing-action", headers=headers)
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_cross_tenant_data_blocked(async_client: AsyncClient, t1: uuid.UUID, t2: uuid.UUID):
    """User authenticated in t1 cannot switch to t2 without a role assignment there."""
    email = f"xten-{t1.hex[:6]}@test.com"
    password = "Pass123!"
    await _seed_user(t1, email, password, ["station:shift:enter"])
    # Seed t2 as a bare tenant (no role for this user)
    async with tenant_session(t2) as session:
        session.add(Tenant(
            id=t2, name=f"Tenant-{t2.hex[:6]}", slug=f"t-{t2.hex[:6]}", tenant_type=TenantType.DEALER
        ))

    login = await async_client.post(
        f"{settings.API_V1_STR}/auth/login",
        json={"email": email, "password": password, "tenant_id": str(t1)},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    resp = await async_client.post(
        f"{settings.API_V1_STR}/auth/switch-context",
        json={"target_tenant_id": str(t2)},
        headers=headers,
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_expired_token_rejected(async_client: AsyncClient):
    """A tampered/invalid JWT is rejected with 401."""
    resp = await async_client.get(
        f"{settings.API_V1_STR}/auth/me",
        headers={"Authorization": "Bearer this.is.not.a.valid.jwt"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_analytics_requires_analytics_view(async_client: AsyncClient, t1: uuid.UUID):
    """User without analytics:view cannot access /analytics/loss."""
    email = f"noanl-{t1.hex[:6]}@test.com"
    password = "Pass123!"
    await _seed_user(t1, email, password, ["station:shift:enter"])

    login = await async_client.post(
        f"{settings.API_V1_STR}/auth/login",
        json={"email": email, "password": password, "tenant_id": str(t1)},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    resp = await async_client.get(f"{settings.API_V1_STR}/analytics/loss", headers=headers)
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_refinery_requires_refinery_view(async_client: AsyncClient, t1: uuid.UUID):
    """User without refinery:view cannot access /refinery/cargoes."""
    email = f"noref-{t1.hex[:6]}@test.com"
    password = "Pass123!"
    await _seed_user(t1, email, password, ["station:shift:enter"])

    login = await async_client.post(
        f"{settings.API_V1_STR}/auth/login",
        json={"email": email, "password": password, "tenant_id": str(t1)},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    resp = await async_client.get(f"{settings.API_V1_STR}/refinery/cargoes", headers=headers)
    assert resp.status_code == 403
