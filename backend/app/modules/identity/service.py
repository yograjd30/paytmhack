"""Identity service: authentication, MFA verification, and refresh token rotation."""

from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy.orm import Session

from app.core.deps import MFA_REQUIRED_ROLES, AuthenticatedActor, Role
from app.core.errors import AppError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    decrypt_field,
    hash_identifier,
    hash_password,
    hash_token,
    verify_password,
    verify_totp_code,
)
from app.modules.audit.service import record_audit_event
from app.modules.identity.models import RefreshToken, User
from app.modules.identity.repository import IdentityRepository
from app.modules.identity.schemas import TokenResponse


def create_user_account(
    db: Session,
    *,
    email: str,
    password: str,
    role: Role,
    tenant_id: str,
    mfa_secret: str | None = None,
    user_id: str | None = None,
) -> User:
    """Create a user with Argon2id password hash and encrypted TOTP secret."""
    repo = IdentityRepository(db)
    uid = user_id or str(uuid4())
    email_digest = hash_identifier(email)
    if repo.get_user_by_email_hash(email_digest) is not None:
        raise AppError(
            code="USER_EXISTS",
            message="An account with this identifier already exists.",
            status_code=409,
        )
    from app.core.security import encrypt_field

    user = User(
        id=uid,
        role=role.value,
        tenant_id=tenant_id,
        email_hash=email_digest,
        password_hash=hash_password(password),
        mfa_secret_enc=encrypt_field(mfa_secret) if mfa_secret else None,
        is_active=True,
    )
    repo.create_user(user)
    return user


def authenticate_user(
    db: Session,
    *,
    email: str,
    password: str,
) -> tuple[TokenResponse, str]:
    """Authenticate email/password and return (TokenResponse, raw_refresh_token)."""
    repo = IdentityRepository(db)
    user = repo.get_user_by_email_hash(hash_identifier(email))
    if user is None or not user.is_active or not verify_password(password, user.password_hash):
        raise AppError(
            code="INVALID_CREDENTIALS",
            message="Invalid email or password.",
            status_code=401,
        )

    role = Role(user.role)
    mfa_required = role in MFA_REQUIRED_ROLES
    mfa_verified = not mfa_required

    access_token = create_access_token(
        user_id=user.id,
        role=user.role,
        tenant_id=user.tenant_id,
        mfa_verified=mfa_verified,
    )
    family_id = str(uuid4())
    raw_refresh, jti, exp = create_refresh_token(user_id=user.id, family_id=family_id)
    repo.create_refresh_token(
        RefreshToken(
            jti=jti,
            user_id=user.id,
            family_id=family_id,
            token_hash=hash_token(raw_refresh),
            expires_at=exp,
        )
    )

    record_audit_event(
        db,
        actor_id=user.id,
        actor_role=user.role,
        action="USER_LOGIN",
        entity_type="user",
        entity_id=user.id,
        payload={"mfa_required": mfa_required},
    )
    db.commit()

    return (
        TokenResponse(
            access_token=access_token,
            role=user.role,
            tenant_id=user.tenant_id,
            mfa_required=mfa_required,
            mfa_verified=mfa_verified,
        ),
        raw_refresh,
    )


def verify_user_mfa(
    db: Session,
    *,
    actor: AuthenticatedActor,
    code: str,
) -> TokenResponse:
    """Verify TOTP code for an authenticated user and issue an MFA-verified access token."""
    repo = IdentityRepository(db)
    user = repo.get_user_by_id(actor.user_id)
    if user is None or not user.is_active or not user.mfa_secret_enc:
        raise AppError(
            code="MFA_FAILED",
            message="MFA verification failed.",
            status_code=401,
        )

    secret = decrypt_field(user.mfa_secret_enc)
    if not verify_totp_code(secret, code):
        raise AppError(
            code="MFA_FAILED",
            message="Invalid MFA code.",
            status_code=401,
        )

    access_token = create_access_token(
        user_id=user.id,
        role=user.role,
        tenant_id=user.tenant_id,
        mfa_verified=True,
    )
    record_audit_event(
        db,
        actor_id=user.id,
        actor_role=user.role,
        action="USER_MFA_VERIFIED",
        entity_type="user",
        entity_id=user.id,
    )
    db.commit()

    return TokenResponse(
        access_token=access_token,
        role=user.role,
        tenant_id=user.tenant_id,
        mfa_required=True,
        mfa_verified=True,
    )


def rotate_refresh_token(
    db: Session,
    *,
    raw_refresh_token: str,
) -> tuple[TokenResponse, str]:
    """Rotate refresh token; revoke entire family if a revoked token is replayed."""
    payload = decode_token(raw_refresh_token, expected_type="refresh")
    jti = str(payload.get("jti", ""))
    user_id = str(payload.get("sub", ""))
    family_id = str(payload.get("family_id", ""))

    repo = IdentityRepository(db)
    existing = repo.get_refresh_token(jti)
    if existing is None or existing.token_hash != hash_token(raw_refresh_token):
        raise AppError(
            code="AUTH_REQUIRED",
            message="Invalid refresh token.",
            status_code=401,
        )

    if existing.revoked_at is not None:
        # Replay detected: revoke the entire family immediately.
        repo.revoke_family(family_id)
        record_audit_event(
            db,
            actor_id=user_id,
            actor_role="unknown",
            action="REFRESH_TOKEN_REUSE_DETECTED",
            entity_type="refresh_token_family",
            entity_id=family_id,
        )
        db.commit()
        raise AppError(
            code="TOKEN_EXPIRED",
            message="Refresh token has been revoked.",
            status_code=401,
        )

    user = repo.get_user_by_id(user_id)
    if user is None or not user.is_active:
        raise AppError(
            code="AUTH_REQUIRED",
            message="Account is inactive.",
            status_code=401,
        )

    new_raw_refresh, new_jti, exp = create_refresh_token(user_id=user.id, family_id=family_id)
    existing.revoked_at = datetime.now(UTC)
    existing.replaced_by_jti = new_jti
    repo.create_refresh_token(
        RefreshToken(
            jti=new_jti,
            user_id=user.id,
            family_id=family_id,
            token_hash=hash_token(new_raw_refresh),
            expires_at=exp,
        )
    )

    role = Role(user.role)
    mfa_required = role in MFA_REQUIRED_ROLES
    access_token = create_access_token(
        user_id=user.id,
        role=user.role,
        tenant_id=user.tenant_id,
        mfa_verified=not mfa_required,
    )
    db.commit()

    return (
        TokenResponse(
            access_token=access_token,
            role=user.role,
            tenant_id=user.tenant_id,
            mfa_required=mfa_required,
            mfa_verified=not mfa_required,
        ),
        new_raw_refresh,
    )


def logout_user(
    db: Session,
    *,
    actor: AuthenticatedActor,
    raw_refresh_token: str | None,
) -> None:
    """Revoke refresh token family on logout and write an audit entry."""
    repo = IdentityRepository(db)
    if raw_refresh_token:
        try:
            payload = decode_token(raw_refresh_token, expected_type="refresh")
            family_id = str(payload.get("family_id", ""))
            if family_id:
                repo.revoke_family(family_id)
        except AppError:
            pass

    record_audit_event(
        db,
        actor_id=actor.user_id,
        actor_role=actor.role.value,
        action="USER_LOGOUT",
        entity_type="user",
        entity_id=actor.user_id,
    )
    db.commit()
