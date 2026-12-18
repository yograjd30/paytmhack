"""Authentication, RBAC permission matrix, MFA enforcement, and tenant RLS dependencies."""

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.db import get_db, set_tenant_context
from app.core.errors import AppError
from app.core.security import decode_token


class Role(StrEnum):
    """Supported Flex Line RBAC roles."""

    MERCHANT = "merchant"
    OPS = "ops"
    RISK = "risk"
    LENDER = "lender"
    AUDITOR = "auditor"
    ADMIN = "admin"
    SERVICE = "service"


class Permission(StrEnum):
    """Granular route permissions."""

    CONSENT_READ_OWN = "consent:read:own"
    CONSENT_WRITE_OWN = "consent:write:own"
    PRIVACY_EXPORT_OWN = "privacy:export:own"
    PRIVACY_ERASE_OWN = "privacy:erase:own"
    MERCHANT_READ_OWN = "merchant:read:own"
    OPS_PORTFOLIO_READ = "ops:portfolio:read"
    OPS_DECISION_READ = "ops:decision:read"
    OPS_KILL_SWITCH_REQUEST = "ops:kill_switch:request"
    OPS_KILL_SWITCH_APPROVE = "ops:kill_switch:approve"
    LENDER_PORTFOLIO_READ = "lender:portfolio:read"
    AUDIT_READ = "audit:read"
    AUDIT_VERIFY = "audit:verify"


MFA_REQUIRED_ROLES: frozenset[Role] = frozenset({Role.OPS, Role.RISK, Role.ADMIN})

ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.MERCHANT: frozenset(
        {
            Permission.CONSENT_READ_OWN,
            Permission.CONSENT_WRITE_OWN,
            Permission.PRIVACY_EXPORT_OWN,
            Permission.PRIVACY_ERASE_OWN,
            Permission.MERCHANT_READ_OWN,
        }
    ),
    Role.OPS: frozenset(
        {
            Permission.OPS_PORTFOLIO_READ,
            Permission.OPS_DECISION_READ,
            Permission.OPS_KILL_SWITCH_REQUEST,
            Permission.OPS_KILL_SWITCH_APPROVE,
            Permission.AUDIT_READ,
        }
    ),
    Role.RISK: frozenset(
        {
            Permission.OPS_PORTFOLIO_READ,
            Permission.OPS_DECISION_READ,
            Permission.OPS_KILL_SWITCH_REQUEST,
            Permission.OPS_KILL_SWITCH_APPROVE,
            Permission.AUDIT_READ,
        }
    ),
    Role.LENDER: frozenset(
        {
            Permission.LENDER_PORTFOLIO_READ,
        }
    ),
    Role.AUDITOR: frozenset(
        {
            Permission.OPS_DECISION_READ,
            Permission.AUDIT_READ,
            Permission.AUDIT_VERIFY,
        }
    ),
    Role.ADMIN: frozenset(Permission),
    Role.SERVICE: frozenset(
        {
            Permission.OPS_PORTFOLIO_READ,
        }
    ),
}


@dataclass(frozen=True, slots=True)
class AuthenticatedActor:
    """Authenticated caller identity extracted from JWT and bound to tenant context."""

    user_id: str
    role: Role
    tenant_id: str
    mfa_verified: bool


_bearer_scheme = HTTPBearer(auto_error=False)


def get_current_actor(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> AuthenticatedActor:
    """Authenticate request via Bearer JWT or httpOnly cookie and set Postgres RLS context."""
    token = credentials.credentials if credentials else request.cookies.get("access_token")
    if not token:
        raise AppError(
            code="AUTH_REQUIRED",
            message="Authentication credentials are required.",
            status_code=401,
        )

    payload = decode_token(token, expected_type="access")
    user_id = str(payload.get("sub", ""))
    role_raw = str(payload.get("role", ""))
    tenant_id = str(payload.get("tenant_id", ""))
    mfa_verified = bool(payload.get("mfa_verified", False))

    if not user_id or not tenant_id:
        raise AppError(
            code="AUTH_REQUIRED",
            message="Invalid authentication claims.",
            status_code=401,
        )

    try:
        role = Role(role_raw)
    except ValueError as exc:
        raise AppError(
            code="AUTH_REQUIRED",
            message="Invalid role claim.",
            status_code=401,
        ) from exc

    set_tenant_context(db, tenant_id=tenant_id, role=role.value)
    return AuthenticatedActor(
        user_id=user_id,
        role=role,
        tenant_id=tenant_id,
        mfa_verified=mfa_verified,
    )


def require_permission(
    permission: Permission,
    *,
    enforce_mfa: bool = True,
) -> Callable[[AuthenticatedActor], AuthenticatedActor]:
    """Return a FastAPI dependency that enforces RBAC permission and ops MFA."""

    def _checker(actor: AuthenticatedActor = Depends(get_current_actor)) -> AuthenticatedActor:
        if enforce_mfa and actor.role in MFA_REQUIRED_ROLES and not actor.mfa_verified:
            raise AppError(
                code="MFA_REQUIRED",
                message="Multi-factor authentication is required for this role.",
                status_code=403,
            )
        allowed = ROLE_PERMISSIONS.get(actor.role, frozenset())
        if permission not in allowed:
            raise AppError(
                code="FORBIDDEN",
                message="You do not have permission to perform this action.",
                status_code=403,
            )
        return actor

    return _checker


def enforce_tenant_access(actor: AuthenticatedActor, resource_tenant_id: str) -> None:
    """Prevent IDOR by hiding cross-tenant resources behind 404."""
    if actor.role == Role.MERCHANT and actor.tenant_id != resource_tenant_id:
        raise AppError(
            code="NOT_FOUND",
            message="Resource not found.",
            status_code=404,
        )
