from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import (
    enforce_login_rate_limit,
    enforce_refresh_rate_limit,
    get_audit_context,
    get_current_user,
)
from app.db.session import get_db_session
from app.models import User
from app.schemas.auth import (
    AuthenticatedUserDataResponse,
    AuthenticatedUserResponse,
    LoginRequest,
    LogoutRequest,
    RefreshTokenRequest,
    TokenPairData,
    TokenPairResponse,
)
from app.services.audit_service import AuditContext
from app.services.auth_service import AuthService, AuthTokenPair

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenPairResponse)
async def login(
    request: LoginRequest,
    http_request: Request,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    audit_context: Annotated[AuditContext, Depends(get_audit_context)],
) -> TokenPairResponse:
    # Counted per client address and account (TASKS [Cao], 2026-12-03).
    await enforce_login_rate_limit(http_request, str(request.email))
    service = AuthService(session)
    token_pair = await service.login(
        email=str(request.email),
        password=request.password.get_secret_value(),
        audit_context=audit_context,
    )
    return _token_pair_response(token_pair, await service.department_name(token_pair.user))


@router.post("/refresh", response_model=TokenPairResponse)
async def refresh(
    request: RefreshTokenRequest,
    rate_limit: Annotated[None, Depends(enforce_refresh_rate_limit)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> TokenPairResponse:
    service = AuthService(session)
    token_pair = await service.refresh(
        refresh_token=request.refresh_token.get_secret_value(),
    )
    return _token_pair_response(token_pair, await service.department_name(token_pair.user))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: LogoutRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Response:
    await AuthService(session).logout(
        refresh_token=request.refresh_token.get_secret_value(),
        current_user=current_user,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=AuthenticatedUserDataResponse)
async def me(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AuthenticatedUserDataResponse:
    department_name = await AuthService(session).department_name(current_user)
    return AuthenticatedUserDataResponse(
        data=AuthenticatedUserResponse.from_user(current_user, department_name=department_name),
        meta=None,
    )


def _token_pair_response(
    token_pair: AuthTokenPair, department_name: str | None
) -> TokenPairResponse:
    return TokenPairResponse(
        data=TokenPairData(
            access_token=token_pair.access_token,
            refresh_token=token_pair.refresh_token,
            expires_in=token_pair.expires_in,
            user=AuthenticatedUserResponse.from_user(
                token_pair.user, department_name=department_name
            ),
        ),
        meta=None,
    )
