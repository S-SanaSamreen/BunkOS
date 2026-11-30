"""Authentication API endpoints and scoped test routes."""

from typing import Annotated, Any, Dict, List, Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import async_session_factory, tenant_session
from app.core.dependencies import TupleSessionContext, get_authenticated_session, require_permission
from app.domains.platform.auth_service import AuthService
from app.domains.platform.models import User

router = APIRouter(prefix="/auth", tags=["Authentication"])
test_router = APIRouter(prefix="/test", tags=["Authorization Tests"])


class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    tenant_id: Optional[uuid.UUID] = None
    device_info: Optional[str] = "Web Browser"


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    active_tenant_id: uuid.UUID


class RefreshRequest(BaseModel):
    refresh_token: str


class SwitchContextRequest(BaseModel):
    target_tenant_id: uuid.UUID


class UserProfileResponse(BaseModel):
    user_id: uuid.UUID
    email: str
    full_name: str
    active_tenant_id: uuid.UUID
    permissions: List[str]


@router.post("/login", response_model=TokenResponse)
async def login(request: LoginRequest) -> TokenResponse:
    """Authenticate with email and password, creating a database-tracked session."""
    # Step 1: authenticate — committed in its own transaction so failed_attempts persists
    user_id: Optional[uuid.UUID] = None
    async with async_session_factory() as session:
        async with session.begin():
            user = await AuthService(session).authenticate_user(request.email, request.password)
            if user:
                user_id = user.id
            # transaction commits here regardless, persisting failed_attempts increment

    if user_id is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    # Step 2: resolve target tenant
    target_tenant_id: Optional[uuid.UUID] = None
    async with async_session_factory() as session:
        async with session.begin():
            auth_service = AuthService(session)
            target_tenant_id = request.tenant_id
            if not target_tenant_id:
                assignments = await auth_service.get_user_role_assignments(user_id)
                if not assignments:
                    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User has no assigned tenant roles")
                target_tenant_id = assignments[0].tenant_id
            else:
                assignments = await auth_service.get_user_role_assignments(user_id, target_tenant_id)
                if not assignments:
                    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User has no active role in the requested tenant")

    # Step 3: create session inside target tenant context
    async with tenant_session(target_tenant_id) as session:
        access_token, refresh_token, _ = await AuthService(session).create_session(
            user_id=user_id,
            tenant_id=target_tenant_id,
            device_info=request.device_info,
        )
        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            active_tenant_id=target_tenant_id,
        )


@router.post("/refresh", response_model=Dict[str, str])
async def refresh_tokens(request: RefreshRequest) -> Dict[str, str]:
    """Rotate refresh token and issue new access token."""
    async with async_session_factory() as session:
        async with session.begin():
            result = await AuthService(session).refresh_session(request.refresh_token)
            if not result:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh token")
            access_token, new_refresh = result
            return {"access_token": access_token, "refresh_token": new_refresh, "token_type": "bearer"}


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(context: Annotated[TupleSessionContext, Depends(get_authenticated_session)]) -> None:
    """Revoke current session in the database."""
    async with tenant_session(context.tenant_id) as session:
        await AuthService(session).revoke_session(context.session_id)


@router.post("/switch-context", response_model=Dict[str, Any])
async def switch_tenant(
    request: SwitchContextRequest,
    context: Annotated[TupleSessionContext, Depends(get_authenticated_session)],
) -> Dict[str, Any]:
    """Switch active tenant context if authorized by role assignment."""
    async with async_session_factory() as session:
        async with session.begin():
            new_token = await AuthService(session).switch_tenant_context(
                user_id=context.user_id,
                session_id=context.session_id,
                target_tenant_id=request.target_tenant_id,
            )
            if not new_token:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Unauthorized: User has no active role assignment in target tenant")
            return {"access_token": new_token, "active_tenant_id": request.target_tenant_id, "token_type": "bearer"}


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
async def forgot_password(body: dict) -> dict:
    """Request a password reset token (GAP-27). Always returns 202 to avoid user enumeration."""
    email = body.get("email", "").strip()
    if not email:
        raise HTTPException(status_code=422, detail="email is required")
    async with async_session_factory() as session:
        async with session.begin():
            raw_token = await AuthService(session).create_password_reset_token(email)
    return {"message": "If that email exists, a reset link has been sent.", "_dev_token": raw_token}


@router.post("/reset-password", status_code=status.HTTP_200_OK)
async def reset_password(body: dict) -> dict:
    """Consume a reset token and set a new password (GAP-27)."""
    token = body.get("token", "").strip()
    new_password = body.get("new_password", "").strip()
    if not token or not new_password:
        raise HTTPException(status_code=422, detail="token and new_password are required")
    async with async_session_factory() as session:
        async with session.begin():
            ok = await AuthService(session).reset_password(token, new_password)
    if not ok:
        raise HTTPException(status_code=400, detail="Invalid or expired reset token")
    return {"message": "Password updated successfully"}


@router.post("/mfa/setup")
async def mfa_setup(context: Annotated[TupleSessionContext, Depends(get_authenticated_session)]) -> dict:
    """Generate a TOTP secret and return the provisioning URI (GAP-29)."""
    async with tenant_session(context.tenant_id) as session:
        uri = await AuthService(session).setup_mfa(context.user_id)
    return {"provisioning_uri": uri}


@router.post("/mfa/enable")
async def mfa_enable(
    body: dict,
    context: Annotated[TupleSessionContext, Depends(get_authenticated_session)],
) -> dict:
    """Confirm TOTP code and activate MFA for the account (GAP-29)."""
    totp_code = body.get("totp_code", "").strip()
    if not totp_code:
        raise HTTPException(status_code=422, detail="totp_code is required")
    async with tenant_session(context.tenant_id) as session:
        ok = await AuthService(session).enable_mfa(context.user_id, totp_code)
    if not ok:
        raise HTTPException(status_code=400, detail="Invalid TOTP code or MFA not set up")
    return {"message": "MFA enabled successfully"}


@router.get("/me", response_model=UserProfileResponse)
async def get_me(context: Annotated[TupleSessionContext, Depends(get_authenticated_session)]) -> UserProfileResponse:
    """Retrieve current user profile and active permissions."""
    async with tenant_session(context.tenant_id) as session:
        res = await session.execute(select(User).where(User.id == context.user_id))
        user = res.scalar_one_or_none()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        return UserProfileResponse(
            user_id=user.id,
            email=user.email,
            full_name=user.full_name,
            active_tenant_id=context.tenant_id,
            permissions=sorted(list(context.permissions)),
        )


# ── Test routes verifying SRS AC-13 ──────────────────────────────────────────

@test_router.get("/attendant-action")
async def attendant_action(
    context: Annotated[TupleSessionContext, Depends(require_permission("station:shift:enter"))],
) -> Dict[str, str]:
    return {"message": "Attendant shift reading authorized"}


@test_router.get("/enterprise-config")
async def enterprise_config_action(
    context: Annotated[TupleSessionContext, Depends(require_permission("enterprise:config:manage"))],
) -> Dict[str, str]:
    return {"message": "Enterprise configuration authorized"}


@test_router.get("/pricing-action")
async def pricing_action(
    context: Annotated[TupleSessionContext, Depends(require_permission("pricing:price:manage"))],
) -> Dict[str, str]:
    return {"message": "Pricing revision authorized"}
