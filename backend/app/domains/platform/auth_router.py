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
    # 1. Verify credentials
    async with async_session_factory() as session:
        auth_service = AuthService(session)
        user = await auth_service.authenticate_user(request.email, request.password)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials",
            )
        user_id = user.id

        # 2. Resolve target tenant
        target_tenant_id = request.tenant_id
        if not target_tenant_id:
            assignments = await auth_service.get_user_role_assignments(user_id)
            if not assignments:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="User has no assigned tenant roles",
                )
            target_tenant_id = assignments[0].tenant_id
        else:
            assignments = await auth_service.get_user_role_assignments(user_id, target_tenant_id)
            if not assignments:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="User has no active role in the requested tenant",
                )

    # 3. Create session inside target tenant context
    async with tenant_session(target_tenant_id) as session:
        auth_service = AuthService(session)
        access_token, refresh_token, session_rec = await auth_service.create_session(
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
            auth_service = AuthService(session)
            result = await auth_service.refresh_session(request.refresh_token)
            if not result:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid or expired refresh token",
                )
            access_token, new_refresh = result
            return {
                "access_token": access_token,
                "refresh_token": new_refresh,
                "token_type": "bearer",
            }


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    context: Annotated[TupleSessionContext, Depends(get_authenticated_session)],
) -> None:
    """Revoke current session in the database."""
    async with tenant_session(context.tenant_id) as session:
        auth_service = AuthService(session)
        await auth_service.revoke_session(context.session_id)


@router.post("/switch-context", response_model=Dict[str, Any])
async def switch_tenant(
    request: SwitchContextRequest,
    context: Annotated[TupleSessionContext, Depends(get_authenticated_session)],
) -> Dict[str, Any]:
    """Switch active tenant context if authorized by role assignment."""
    async with async_session_factory() as session:
        async with session.begin():
            auth_service = AuthService(session)
            new_token = await auth_service.switch_tenant_context(
                user_id=context.user_id,
                session_id=context.session_id,
                target_tenant_id=request.target_tenant_id,
            )
            if not new_token:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Unauthorized: User has no active role assignment in target tenant",
                )
            return {
                "access_token": new_token,
                "active_tenant_id": request.target_tenant_id,
                "token_type": "bearer",
            }


@router.get("/me", response_model=UserProfileResponse)
async def get_me(
    context: Annotated[TupleSessionContext, Depends(get_authenticated_session)],
) -> UserProfileResponse:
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


# --- Test routes verifying SRS AC-13 Role & Scope Enforcement ---

@test_router.get("/attendant-action")
async def attendant_action(
    context: Annotated[TupleSessionContext, Depends(require_permission("station:shift:enter"))],
) -> Dict[str, str]:
    """Action permitted to Pump Attendant."""
    return {"message": "Attendant shift reading authorized"}


@test_router.get("/enterprise-config")
async def enterprise_config_action(
    context: Annotated[TupleSessionContext, Depends(require_permission("enterprise:config:manage"))],
) -> Dict[str, str]:
    """Action strictly restricted to Enterprise Admin."""
    return {"message": "Enterprise configuration authorized"}


@test_router.get("/pricing-action")
async def pricing_action(
    context: Annotated[TupleSessionContext, Depends(require_permission("pricing:price:manage"))],
) -> Dict[str, str]:
    """Action strictly restricted to Pricing Manager."""
    return {"message": "Pricing revision authorized"}
