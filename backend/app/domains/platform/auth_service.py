"""Authentication and identity domain service.

Sprint 1 additions (GAP-27, GAP-28, GAP-29):
- Login throttling: 5 failed attempts -> 15-minute lockout
- Password reset: single-use SHA-256 hashed tokens, 1-hour expiry
- TOTP MFA: pyotp-based, enforced for mfa_enabled users
"""

import secrets
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import List, Optional, Set, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.domains.platform.models import (
    PasswordResetToken,
    Permission,
    Role,
    RoleAssignment,
    RolePermission,
    SessionRecord,
    SessionStatus,
    User,
)

MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES = 15
RESET_TOKEN_EXPIRE_MINUTES = 60


class AuthService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_user(
        self,
        email: str,
        password: str,
        full_name: str,
        is_superuser: bool = False,
    ) -> User:
        hashed = hash_password(password)
        user = User(
            email=email.lower().strip(),
            hashed_password=hashed,
            full_name=full_name,
            is_superuser=is_superuser,
        )
        self.session.add(user)
        await self.session.flush()
        return user

    async def authenticate_user(self, email: str, password: str) -> Optional[User]:
        """Authenticate with throttling and lockout (GAP-28)."""
        result = await self.session.execute(
            select(User).where(User.email == email.lower().strip(), User.is_active.is_(True))
        )
        user = result.scalar_one_or_none()
        if not user:
            return None

        now = datetime.now(timezone.utc)
        if user.locked_until and user.locked_until > now:
            return None

        if not verify_password(password, user.hashed_password):
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= MAX_FAILED_ATTEMPTS:
                user.locked_until = now + timedelta(minutes=LOCKOUT_MINUTES)
            # Flush so the caller can commit before raising 401
            await self.session.flush()
            return None

        # Success — reset counter
        user.failed_login_attempts = 0
        user.locked_until = None
        await self.session.flush()
        return user

    async def get_user_role_assignments(
        self,
        user_id: uuid.UUID,
        tenant_id: Optional[uuid.UUID] = None,
    ) -> List[RoleAssignment]:
        today = date.today()
        query = select(RoleAssignment).where(
            RoleAssignment.user_id == user_id,
            RoleAssignment.is_active.is_(True),
            RoleAssignment.validity_start <= today,
            (RoleAssignment.validity_end.is_(None) | (RoleAssignment.validity_end >= today)),
        )
        if tenant_id:
            query = query.where(RoleAssignment.tenant_id == tenant_id)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def get_user_permissions(
        self,
        user_id: uuid.UUID,
        tenant_id: uuid.UUID,
    ) -> Set[str]:
        assignments = await self.get_user_role_assignments(user_id, tenant_id)
        if not assignments:
            return set()
        role_ids = [a.role_id for a in assignments]
        query = (
            select(Permission.code)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .where(RolePermission.role_id.in_(role_ids))
        )
        res = await self.session.execute(query)
        return set(res.scalars().all())

    async def create_session(
        self,
        user_id: uuid.UUID,
        tenant_id: uuid.UUID,
        device_info: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> Tuple[str, str, SessionRecord]:
        refresh_token = generate_refresh_token()
        hashed_refresh = hash_refresh_token(refresh_token)
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

        session_record = SessionRecord(
            id=uuid.uuid4(),
            user_id=user_id,
            tenant_id=tenant_id,
            refresh_token_hash=hashed_refresh,
            device_info=device_info,
            ip_address=ip_address,
            status=SessionStatus.ACTIVE,
            expires_at=expires_at,
            created_at=now,
            last_active_at=now,
        )
        self.session.add(session_record)
        await self.session.flush()

        permissions = await self.get_user_permissions(user_id, tenant_id)
        access_token = create_access_token({
            "sub": str(user_id),
            "tid": str(tenant_id),
            "sid": str(session_record.id),
            "permissions": list(permissions),
        })
        return access_token, refresh_token, session_record

    async def refresh_session(self, raw_refresh_token: str) -> Optional[Tuple[str, str]]:
        hashed_token = hash_refresh_token(raw_refresh_token)
        now = datetime.now(timezone.utc)
        result = await self.session.execute(
            select(SessionRecord).where(
                SessionRecord.refresh_token_hash == hashed_token,
                SessionRecord.status == SessionStatus.ACTIVE,
                SessionRecord.expires_at > now,
            )
        )
        session_record = result.scalar_one_or_none()
        if not session_record:
            return None

        new_refresh_token = generate_refresh_token()
        session_record.refresh_token_hash = hash_refresh_token(new_refresh_token)
        session_record.last_active_at = now
        await self.session.flush()

        permissions = await self.get_user_permissions(session_record.user_id, session_record.tenant_id)
        access_token = create_access_token({
            "sub": str(session_record.user_id),
            "tid": str(session_record.tenant_id),
            "sid": str(session_record.id),
            "permissions": list(permissions),
        })
        return access_token, new_refresh_token

    async def revoke_session(self, session_id: uuid.UUID) -> bool:
        result = await self.session.execute(
            select(SessionRecord).where(SessionRecord.id == session_id)
        )
        session_record = result.scalar_one_or_none()
        if not session_record:
            return False
        session_record.status = SessionStatus.REVOKED
        await self.session.flush()
        return True

    async def switch_tenant_context(
        self,
        user_id: uuid.UUID,
        session_id: uuid.UUID,
        target_tenant_id: uuid.UUID,
    ) -> Optional[str]:
        assignments = await self.get_user_role_assignments(user_id, target_tenant_id)
        if not assignments:
            return None

        result = await self.session.execute(
            select(SessionRecord).where(
                SessionRecord.id == session_id,
                SessionRecord.user_id == user_id,
                SessionRecord.status == SessionStatus.ACTIVE,
            )
        )
        session_record = result.scalar_one_or_none()
        if not session_record:
            return None

        session_record.tenant_id = target_tenant_id
        session_record.last_active_at = datetime.now(timezone.utc)
        await self.session.flush()

        permissions = await self.get_user_permissions(user_id, target_tenant_id)
        return create_access_token({
            "sub": str(user_id),
            "tid": str(target_tenant_id),
            "sid": str(session_id),
            "permissions": list(permissions),
        })

    # ── Password Reset (GAP-27) ───────────────────────────────────────────────

    async def create_password_reset_token(self, email: str) -> Optional[str]:
        """Generate a single-use reset token. Returns raw token or None if user not found."""
        result = await self.session.execute(
            select(User).where(User.email == email.lower().strip(), User.is_active.is_(True))
        )
        user = result.scalar_one_or_none()
        if not user:
            return None

        raw_token = secrets.token_urlsafe(32)
        self.session.add(PasswordResetToken(
            id=uuid.uuid4(),
            user_id=user.id,
            token_hash=hash_refresh_token(raw_token),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=RESET_TOKEN_EXPIRE_MINUTES),
        ))
        await self.session.flush()
        return raw_token

    async def reset_password(self, raw_token: str, new_password: str) -> bool:
        """Consume a reset token and update the user's password."""
        now = datetime.now(timezone.utc)
        result = await self.session.execute(
            select(PasswordResetToken).where(
                PasswordResetToken.token_hash == hash_refresh_token(raw_token),
                PasswordResetToken.used_at.is_(None),
                PasswordResetToken.expires_at > now,
            )
        )
        token_record = result.scalar_one_or_none()
        if not token_record:
            return False

        token_record.used_at = now

        user_result = await self.session.execute(select(User).where(User.id == token_record.user_id))
        user = user_result.scalar_one_or_none()
        if not user:
            return False

        user.hashed_password = hash_password(new_password)
        user.failed_login_attempts = 0
        user.locked_until = None
        await self.session.flush()
        return True

    # ── TOTP MFA (GAP-29) ─────────────────────────────────────────────────────

    async def setup_mfa(self, user_id: uuid.UUID) -> str:
        """Generate and store a TOTP secret. Returns the provisioning URI."""
        import pyotp
        result = await self.session.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if not user:
            raise ValueError("User not found")
        secret = pyotp.random_base32()
        user.mfa_secret = secret
        await self.session.flush()
        return pyotp.TOTP(secret).provisioning_uri(name=user.email, issuer_name="BunkOS")

    async def enable_mfa(self, user_id: uuid.UUID, totp_code: str) -> bool:
        """Verify TOTP code and enable MFA for the user."""
        import pyotp
        result = await self.session.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if not user or not user.mfa_secret:
            return False
        if not pyotp.TOTP(user.mfa_secret).verify(totp_code, valid_window=1):
            return False
        user.mfa_enabled = True
        await self.session.flush()
        return True

    async def verify_mfa(self, user_id: uuid.UUID, totp_code: str) -> bool:
        """Verify a TOTP code for an MFA-enabled user."""
        import pyotp
        result = await self.session.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if not user or not user.mfa_enabled or not user.mfa_secret:
            return False
        return pyotp.TOTP(user.mfa_secret).verify(totp_code, valid_window=1)
