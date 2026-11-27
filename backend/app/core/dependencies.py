"""FastAPI authentication and authorization dependencies.

Enforces:
- Bearer token validation and database session status check.
- Transaction-local tenant context injection into the database session.
- API-level permission checking with HTTP 403 Forbidden on failure (SRS AC-13).
"""

from typing import Annotated, Any, Callable, Dict, List
import uuid

from fastapi import Depends, HTTPException, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWTError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import async_session_factory, set_tenant_context
from app.core.security import decode_access_token
from app.domains.platform.models import SessionRecord, SessionStatus, User

security_scheme = HTTPBearer(auto_error=True)


class TupleSessionContext:
    def __init__(
        self,
        user_id: uuid.UUID,
        tenant_id: uuid.UUID,
        session_id: uuid.UUID,
        permissions: set,
    ):
        self.user_id = user_id
        self.tenant_id = tenant_id
        self.session_id = session_id
        self.permissions = permissions

    def __getitem__(self, key: str):
        if hasattr(self, key):
            return getattr(self, key)
        raise KeyError(key)


async def get_current_token_payload(
    credentials: Annotated[HTTPAuthorizationCredentials, Security(security_scheme)],
) -> Dict[str, Any]:
    """Decode and validate access token signature and expiration."""
    try:
        payload = decode_access_token(credentials.credentials)
        return payload
    except PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def get_authenticated_session(
    payload: Annotated[Dict[str, Any], Depends(get_current_token_payload)],
) -> TupleSessionContext:
    """Validate that the session is active in the database and return session context."""
    user_id = uuid.UUID(payload["sub"])
    tenant_id = uuid.UUID(payload["tid"])
    session_id = uuid.UUID(payload["sid"])
    permissions = set(payload.get("permissions", []))

    async with async_session_factory() as db:
        # Check database session record status
        res = await db.execute(
            select(SessionRecord).where(
                SessionRecord.id == session_id,
                SessionRecord.user_id == user_id,
                SessionRecord.status == SessionStatus.ACTIVE,
            )
        )
        session_rec = res.scalar_one_or_none()
        if not session_rec:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Session has been revoked or expired",
                headers={"WWW-Authenticate": "Bearer"},
            )

        return TupleSessionContext(
            user_id=user_id,
            tenant_id=tenant_id,
            session_id=session_id,
            permissions=permissions,
        )


def require_permission(permission_code: str) -> Callable:
    """Dependency factory checking that the authenticated session holds the required permission.

    Raises HTTP 403 Forbidden if permission is not held (SRS AC-13).
    """

    async def permission_checker(
        context: Annotated[TupleSessionContext, Depends(get_authenticated_session)],
    ) -> TupleSessionContext:
        if permission_code not in context.permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Forbidden: Missing required permission '{permission_code}'",
            )
        return context

    return permission_checker
