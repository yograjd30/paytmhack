"""Pydantic request and response schemas for identity endpoints."""

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class LoginRequest(BaseModel):
    """Login credentials payload."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class MfaVerifyRequest(BaseModel):
    """TOTP verification payload for ops/risk/admin roles."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=6, max_length=8)


class TokenResponse(BaseModel):
    """Authentication token response."""

    access_token: str
    token_type: str = "bearer"  # noqa: S105
    role: str
    tenant_id: str
    mfa_required: bool = False
    mfa_verified: bool = False


class LogoutResponse(BaseModel):
    """Logout confirmation."""

    status: str = "logged_out"
