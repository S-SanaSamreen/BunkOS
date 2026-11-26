"""Authentication and identity domain service.

Manages user authentication, Argon2id passwords, scoped role assignments,
and token/session lifecycles with refresh rotation and revocation.
"""

from datetime import date, datetime, timedelta, timezone
from typing import List, Optional, Set, Tuple
import uuid

from sqlalchemy import select, update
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
    Permission,
    Role,
    RoleAssignment,
    RolePermission,
    SessionRecord,
    SessionStatus,
    User,
)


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
        """Create a new user with an Argon2id hashed password."""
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
        """Authenticate user using constant-time Argon2id verification."""
        result = await self.session.execute(
            select(User).where(User.email == email.lower().strip(), User.is_active.is_(True))
        )
        user = result.scalar_one_or_none()
        if not user:
            return None
        if not verify_password(password, user.hashed_password):
            return None
        return user

    async def get_user_role_assignments(
        self,
        user_id: uuid.UUID,
        tenant_id: Optional[uuid.UUID] = None,
    ) -> List[RoleAssignment]:
        """Fetch active role assignments for user, optionally filtered by tenant."""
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
        """Get the set of distinct permission codes granted to the user in the specified tenant."""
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
        """Create a new database session, issue access token and opaque refresh token."""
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
        access_token_payload = {
            "sub": str(user_id),
            "tid": str(tenant_id),
            "sid": str(session_record.id),
            "permissions": list(permissions),
        }
        access_token = create_access_token(access_token_payload)
        return access_token, refresh_token, session_record

    async def refresh_session(self, raw_refresh_token: str) -> Optional[Tuple[str, str]]:
        """Validate refresh token, rotate it, and return new access and refresh tokens."""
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

        # Refresh token rotation: generate new refresh token and update hash
        new_refresh_token = generate_refresh_token()
        session_record.refresh_token_hash = hash_refresh_token(new_refresh_token)
        session_record.last_active_at = now
        await self.session.flush()

        permissions = await self.get_user_permissions(session_record.user_id, session_record.tenant_id)
        access_token_payload = {
            "sub": str(session_record.user_id),
            "tid": str(session_record.tenant_id),
            "sid": str(session_record.id),
            "permissions": list(permissions),
        }
        access_token = create_access_token(access_token_payload)
        return access_token, new_refresh_token

    async def revoke_session(self, session_id: uuid.UUID) -> bool:
        """Revoke a session immediately."""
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
        """Switch active tenant context if the user has an active role assignment in target tenant."""
        assignments = await self.get_user_role_assignments(user_id, target_tenant_id)
        if not assignments:
            return None  # Unauthorized to access target tenant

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

        # Update session active tenant
        session_record.tenant_id = target_tenant_id
        session_record.last_active_at = datetime.now(timezone.utc)
        await self.session.flush()

        permissions = await self.get_user_permissions(user_id, target_tenant_id)
        new_payload = {
            "sub": str(user_id),
            "tid": str(target_tenant_id),
            "sid": str(session_id),
            "permissions": list(permissions),
        }
        return create_access_token(new_payload)
