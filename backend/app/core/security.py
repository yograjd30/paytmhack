"""Cryptographic primitives: Argon2id passwords, PyJWT tokens, AES-256-GCM PII encryption, TOTP."""

import base64
import hashlib
import hmac
import os
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import jwt
import pyotp
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import get_settings
from app.core.errors import AppError

_ph = PasswordHasher()


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _ph.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    try:
        return _ph.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def hash_identifier(value: str, secret: str | None = None) -> str:
    """Compute a deterministic HMAC-SHA256 hex digest for indexing identifiers without plaintext."""
    key_str = secret if secret is not None else get_settings().jwt_secret_key
    if not key_str:
        raise AppError(
            code="INTERNAL_ERROR",
            message="Security configuration is incomplete.",
            status_code=500,
        )
    normalized = value.strip().lower().encode("utf-8")
    return hmac.new(key_str.encode("utf-8"), normalized, hashlib.sha256).hexdigest()


def hash_token(token: str) -> str:
    """Hash an opaque token (e.g. refresh token) with SHA-256 for storage."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _resolve_aes_key(raw_key: str | None = None) -> bytes:
    key_str = raw_key if raw_key is not None else get_settings().pii_encryption_key
    if not key_str:
        raise AppError(
            code="INTERNAL_ERROR",
            message="Encryption key is not configured.",
            status_code=500,
        )
    try:
        decoded = base64.urlsafe_b64decode(key_str.encode("ascii"))
        if len(decoded) == 32:
            return decoded
    except Exception:  # noqa: S110
        pass
    return hashlib.sha256(key_str.encode("utf-8")).digest()


def encrypt_field(plaintext: str, key: str | None = None) -> str:
    """Encrypt a PII string with AES-256-GCM and return a base64url nonce+ciphertext blob."""
    aes_key = _resolve_aes_key(key)
    nonce = os.urandom(12)
    ct = AESGCM(aes_key).encrypt(nonce, plaintext.encode("utf-8"), None)
    return base64.urlsafe_b64encode(nonce + ct).decode("ascii")


def decrypt_field(token: str, key: str | None = None) -> str:
    """Decrypt a base64url AES-256-GCM blob back to plaintext."""
    aes_key = _resolve_aes_key(key)
    raw = base64.urlsafe_b64decode(token.encode("ascii"))
    nonce, ct = raw[:12], raw[12:]
    pt = AESGCM(aes_key).decrypt(nonce, ct, None)
    return pt.decode("utf-8")


def create_access_token(
    *,
    user_id: str,
    role: str,
    tenant_id: str,
    mfa_verified: bool,
    ttl_minutes: int | None = None,
) -> str:
    """Create a short-lived signed JWT access token."""
    settings = get_settings()
    minimum_bytes = {"HS256": 32, "HS384": 48, "HS512": 64}.get(settings.jwt_algorithm)
    if minimum_bytes is None or len(settings.jwt_secret_key.encode("utf-8")) < minimum_bytes:
        raise AppError(
            code="INTERNAL_ERROR",
            message="JWT signing configuration is invalid or too weak.",
            status_code=500,
        )
    now = datetime.now(UTC)
    exp = now + timedelta(minutes=ttl_minutes or settings.jwt_access_ttl_minutes)
    payload: dict[str, Any] = {
        "sub": user_id,
        "role": role,
        "tenant_id": tenant_id,
        "mfa_verified": mfa_verified,
        "type": "access",
        "jti": str(uuid4()),
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def create_refresh_token(
    *,
    user_id: str,
    family_id: str,
    ttl_days: int | None = None,
) -> tuple[str, str, datetime]:
    """Create a rotating JWT refresh token and return (token, jti, expires_at)."""
    settings = get_settings()
    minimum_bytes = {"HS256": 32, "HS384": 48, "HS512": 64}.get(settings.jwt_algorithm)
    if minimum_bytes is None or len(settings.jwt_secret_key.encode("utf-8")) < minimum_bytes:
        raise AppError(
            code="INTERNAL_ERROR",
            message="JWT signing configuration is invalid or too weak.",
            status_code=500,
        )
    now = datetime.now(UTC)
    exp = now + timedelta(days=ttl_days or settings.jwt_refresh_ttl_days)
    jti = str(uuid4())
    payload: dict[str, Any] = {
        "sub": user_id,
        "family_id": family_id,
        "type": "refresh",
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, jti, exp


def decode_token(token: str, expected_type: str = "access") -> dict[str, Any]:
    """Decode and validate a JWT token, raising AppError(401) on any failure."""
    settings = get_settings()
    minimum_bytes = {"HS256": 32, "HS384": 48, "HS512": 64}.get(settings.jwt_algorithm)
    if minimum_bytes is None or len(settings.jwt_secret_key.encode("utf-8")) < minimum_bytes:
        raise AppError(
            code="INTERNAL_ERROR",
            message="JWT signing configuration is invalid or too weak.",
            status_code=500,
        )
    try:
        payload: dict[str, Any] = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
    except jwt.ExpiredSignatureError as exc:
        raise AppError(
            code="TOKEN_EXPIRED",
            message="Authentication token has expired.",
            status_code=401,
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise AppError(
            code="AUTH_REQUIRED",
            message="Invalid authentication token.",
            status_code=401,
        ) from exc

    if payload.get("type") != expected_type:
        raise AppError(
            code="AUTH_REQUIRED",
            message="Invalid token type.",
            status_code=401,
        )
    return payload


def generate_totp_secret() -> str:
    """Generate a new base32 TOTP secret."""
    return pyotp.random_base32()


def verify_totp_code(secret: str, code: str) -> bool:
    """Verify a 6-digit TOTP code with a 1-step clock tolerance."""
    totp = pyotp.TOTP(secret)
    return bool(totp.verify(code, valid_window=1))
