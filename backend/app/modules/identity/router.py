"""Identity HTTP router."""

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.deps import AuthenticatedActor, get_current_actor
from app.core.errors import AppError
from app.modules.identity.schemas import (
    LoginRequest,
    LogoutResponse,
    MfaVerifyRequest,
    TokenResponse,
)
from app.modules.identity.service import (
    authenticate_user,
    logout_user,
    rotate_refresh_token,
    verify_user_mfa,
)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def _set_auth_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    settings = get_settings()
    secure = settings.app_env == "production"
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=secure,
        samesite="lax",
        path="/",
    )
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=secure,
        samesite="lax",
        path="/api/v1/auth",
    )


@router.post("/login", response_model=TokenResponse)
def login(
    body: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Authenticate user with email and password."""
    token_resp, raw_refresh = authenticate_user(db, email=body.email, password=body.password)
    _set_auth_cookies(response, token_resp.access_token, raw_refresh)
    return token_resp


@router.post("/mfa/verify", response_model=TokenResponse)
def mfa_verify(
    body: MfaVerifyRequest,
    response: Response,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Verify TOTP MFA code for ops/risk/admin accounts."""
    token_resp = verify_user_mfa(db, actor=actor, code=body.code)
    settings = get_settings()
    response.set_cookie(
        key="access_token",
        value=token_resp.access_token,
        httponly=True,
        secure=settings.app_env == "production",
        samesite="lax",
        path="/",
    )
    return token_resp


@router.post("/refresh", response_model=TokenResponse)
def refresh(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Rotate refresh token from httpOnly cookie and issue new access token."""
    raw_refresh = request.cookies.get("refresh_token")
    if not raw_refresh:
        raise AppError(
            code="AUTH_REQUIRED",
            message="Refresh token cookie is missing.",
            status_code=401,
        )
    token_resp, new_raw_refresh = rotate_refresh_token(db, raw_refresh_token=raw_refresh)
    _set_auth_cookies(response, token_resp.access_token, new_raw_refresh)
    return token_resp


@router.post("/logout", response_model=LogoutResponse)
def logout(
    request: Request,
    response: Response,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: Session = Depends(get_db),
) -> LogoutResponse:
    """Revoke refresh token family and clear auth cookies."""
    raw_refresh = request.cookies.get("refresh_token")
    logout_user(db, actor=actor, raw_refresh_token=raw_refresh)
    response.delete_cookie("access_token", path="/")
    response.delete_cookie("refresh_token", path="/api/v1/auth")
    return LogoutResponse()
