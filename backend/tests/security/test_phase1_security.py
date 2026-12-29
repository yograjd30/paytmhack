"""Phase 1 security tests: RBAC, MFA, IDOR, consent revocation, audit chain, refresh rotation."""

from collections.abc import Generator

import pyotp
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, update
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.core.db import Base, get_db
from app.core.deps import Role
from app.core.errors import AppError
from app.core.security import create_access_token, generate_totp_secret
from app.main import create_app
from app.modules.audit.models import AuditLog
from app.modules.audit.service import record_audit_event, verify_audit_chain
from app.modules.identity.service import create_user_account
from app.modules.merchants.service import create_merchant_profile


@pytest.fixture()
def test_env(
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-jwt-secret-key-at-least-32-bytes")
    monkeypatch.setenv("PII_ENCRYPTION_KEY", "test-only-pii-encryption-key-32-bytes")
    get_settings.cache_clear()

    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(
        bind=engine, autocommit=False, autoflush=False, expire_on_commit=False
    )

    app = create_app()

    def _override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db

    with TestClient(app) as client:
        yield client, TestingSessionLocal

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    get_settings.cache_clear()


def _seed_merchant(db: Session, *, email: str, password: str, merchant_id: str, name: str) -> str:
    user = create_user_account(
        db,
        email=email,
        password=password,
        role=Role.MERCHANT,
        tenant_id=merchant_id,
    )
    create_merchant_profile(
        db,
        merchant_id=merchant_id,
        user_id=user.id,
        name=name,
        segment="kirana",
        language="kn",
    )
    db.commit()
    return user.id


def test_authorization_matrix_and_mfa_enforcement(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = test_env

    # Unauthenticated access is rejected on protected routes
    assert client.get("/api/v1/merchants/me").status_code == 401
    assert client.get("/api/v1/consents").status_code == 401
    assert client.get("/api/v1/audit").status_code == 401

    with session_factory() as db:
        _seed_merchant(
            db,
            email="ramesh@synthetic.example.com",
            password="StrongPassword123!",
            merchant_id="m-ramesh",
            name="Ramesh Synthetic Kirana",
        )
        ops_secret = generate_totp_secret()
        create_user_account(
            db,
            email="ops@synthetic.example.com",
            password="OpsPassword123!",
            role=Role.OPS,
            tenant_id="internal",
            mfa_secret=ops_secret,
        )
        db.commit()

    # Merchant cannot access audit routes
    merchant_login = client.post(
        "/api/v1/auth/login",
        json={"email": "ramesh@synthetic.example.com", "password": "StrongPassword123!"},
    )
    assert merchant_login.status_code == 200
    m_token = merchant_login.json()["access_token"]
    assert (
        client.get("/api/v1/audit", headers={"Authorization": f"Bearer {m_token}"}).status_code
        == 403
    )

    # Ops user requires MFA before accessing ops/audit endpoints
    ops_login = client.post(
        "/api/v1/auth/login",
        json={"email": "ops@synthetic.example.com", "password": "OpsPassword123!"},
    )
    assert ops_login.status_code == 200
    assert ops_login.json()["mfa_required"] is True
    assert ops_login.json()["mfa_verified"] is False
    ops_pre_mfa = ops_login.json()["access_token"]

    res_pre = client.get("/api/v1/audit", headers={"Authorization": f"Bearer {ops_pre_mfa}"})
    assert res_pre.status_code == 403
    assert res_pre.json()["error"]["code"] == "MFA_REQUIRED"

    # Complete TOTP verification
    code = pyotp.TOTP(ops_secret).now()
    mfa_res = client.post(
        "/api/v1/auth/mfa/verify",
        json={"code": code},
        headers={"Authorization": f"Bearer {ops_pre_mfa}"},
    )
    assert mfa_res.status_code == 200
    ops_post_mfa = mfa_res.json()["access_token"]

    # Ops can read audit, but cannot verify or access merchant own routes
    assert (
        client.get("/api/v1/audit", headers={"Authorization": f"Bearer {ops_post_mfa}"}).status_code
        == 200
    )
    assert (
        client.get(
            "/api/v1/audit/verify", headers={"Authorization": f"Bearer {ops_post_mfa}"}
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/api/v1/consents", headers={"Authorization": f"Bearer {ops_post_mfa}"}
        ).status_code
        == 403
    )

    # Auditor can verify audit chain
    auditor_token = create_access_token(
        user_id="aud-1", role=Role.AUDITOR.value, tenant_id="internal", mfa_verified=True
    )
    verify_res = client.get(
        "/api/v1/audit/verify", headers={"Authorization": f"Bearer {auditor_token}"}
    )
    assert verify_res.status_code == 200
    assert verify_res.json()["valid"] is True


def test_idor_merchant_cannot_access_other_merchant_records(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = test_env
    with session_factory() as db:
        _seed_merchant(
            db,
            email="m1@synthetic.example.com",
            password="StrongPassword123!",
            merchant_id="m-001",
            name="Merchant One Synthetic",
        )
        _seed_merchant(
            db,
            email="m2@synthetic.example.com",
            password="StrongPassword123!",
            merchant_id="m-002",
            name="Merchant Two Synthetic",
        )

    m1_token = client.post(
        "/api/v1/auth/login",
        json={"email": "m1@synthetic.example.com", "password": "StrongPassword123!"},
    ).json()["access_token"]
    m2_token = client.post(
        "/api/v1/auth/login",
        json={"email": "m2@synthetic.example.com", "password": "StrongPassword123!"},
    ).json()["access_token"]

    # Merchant 2 grants consent
    c_res = client.post(
        "/api/v1/consents",
        json={"purpose": "settlement_forecast", "scope": "daily_settlements", "ttl_days": 30},
        headers={"Authorization": f"Bearer {m2_token}"},
    )
    assert c_res.status_code == 201
    m2_consent_id = c_res.json()["id"]

    # Merchant 1 cannot read Merchant 2's profile (returns 404 to avoid leaking existence)
    idor_profile = client.get(
        "/api/v1/merchants/m-002",
        headers={"Authorization": f"Bearer {m1_token}"},
    )
    assert idor_profile.status_code == 404

    # Merchant 1 cannot revoke Merchant 2's consent
    idor_revoke = client.post(
        f"/api/v1/consents/{m2_consent_id}/revoke",
        headers={"Authorization": f"Bearer {m1_token}"},
    )
    assert idor_revoke.status_code == 404


def test_consent_revocation_blocks_next_data_read(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = test_env
    with session_factory() as db:
        _seed_merchant(
            db,
            email="consent@synthetic.example.com",
            password="StrongPassword123!",
            merchant_id="m-consent",
            name="Consent Merchant Synthetic",
        )

    token = client.post(
        "/api/v1/auth/login",
        json={"email": "consent@synthetic.example.com", "password": "StrongPassword123!"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Before consent: blocked
    r0 = client.get("/api/v1/merchants/me/settlements", headers=headers)
    assert r0.status_code == 403
    assert r0.json()["error"]["code"] == "CONSENT_REQUIRED"

    # Grant consent: allowed
    c_res = client.post(
        "/api/v1/consents",
        json={"purpose": "settlement_forecast", "scope": "daily_settlements", "ttl_days": 90},
        headers=headers,
    )
    assert c_res.status_code == 201
    consent_id = c_res.json()["id"]

    r1 = client.get("/api/v1/merchants/me/settlements", headers=headers)
    assert r1.status_code == 200

    # Revoke consent: immediately blocked on next read
    rev = client.post(f"/api/v1/consents/{consent_id}/revoke", headers=headers)
    assert rev.status_code == 200
    assert rev.json()["revoked_at"] is not None

    r2 = client.get("/api/v1/merchants/me/settlements", headers=headers)
    assert r2.status_code == 403
    assert r2.json()["error"]["code"] == "CONSENT_REQUIRED"


def test_audit_chain_verification_detects_tampered_row(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    _client, session_factory = test_env
    with session_factory() as db:
        record_audit_event(
            db,
            actor_id="u-1",
            actor_role="merchant",
            action="TEST_EVENT_1",
            entity_type="merchant",
            entity_id="m-1",
        )
        e2 = record_audit_event(
            db,
            actor_id="u-1",
            actor_role="merchant",
            action="TEST_EVENT_2",
            entity_type="merchant",
            entity_id="m-1",
        )
        db.commit()

        assert verify_audit_chain(db).valid is True

        # Tamper with row 2's action directly in DB
        db.execute(update(AuditLog).where(AuditLog.seq == e2.seq).values(action="TAMPERED_EVENT"))
        db.commit()

        result = verify_audit_chain(db)
        assert result.valid is False
        assert result.broken_seq == e2.seq
        assert result.reason == "entry_hash_mismatch"


def test_refresh_token_rotation_and_replay_detection(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = test_env
    with session_factory() as db:
        _seed_merchant(
            db,
            email="rotate@synthetic.example.com",
            password="StrongPassword123!",
            merchant_id="m-rotate",
            name="Rotate Synthetic",
        )

    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "rotate@synthetic.example.com", "password": "StrongPassword123!"},
    )
    assert login_res.status_code == 200
    old_refresh = login_res.cookies.get("refresh_token")
    assert old_refresh is not None

    # First refresh succeeds and rotates cookie
    ref1 = client.post("/api/v1/auth/refresh", cookies={"refresh_token": old_refresh})
    assert ref1.status_code == 200
    new_refresh = ref1.cookies.get("refresh_token")
    assert new_refresh is not None
    assert new_refresh != old_refresh

    # Replaying the old refresh token fails and revokes the family
    replay = client.post("/api/v1/auth/refresh", cookies={"refresh_token": old_refresh})
    assert replay.status_code == 401

    # Even the previously valid rotated token is now revoked because family was compromised
    after_compromise = client.post("/api/v1/auth/refresh", cookies={"refresh_token": new_refresh})
    assert after_compromise.status_code == 401


def test_privacy_export_and_erase_flow(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = test_env
    with session_factory() as db:
        _seed_merchant(
            db,
            email="dpdp@synthetic.example.com",
            password="StrongPassword123!",
            merchant_id="m-dpdp",
            name="DPDP Synthetic Store",
        )

    token = client.post(
        "/api/v1/auth/login",
        json={"email": "dpdp@synthetic.example.com", "password": "StrongPassword123!"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    client.post(
        "/api/v1/consents",
        json={"purpose": "settlement_forecast", "scope": "daily_settlements", "ttl_days": 30},
        headers=headers,
    )

    exp = client.get("/api/v1/privacy/export", headers=headers)
    assert exp.status_code == 200
    assert exp.json()["profile"]["name"] == "DPDP Synthetic Store"
    assert len(exp.json()["consents"]) == 1

    erase = client.post("/api/v1/privacy/erase", headers=headers)
    assert erase.status_code == 200
    assert erase.json()["status"] == "erased"
    assert erase.json()["revoked_consents"] == 1

    profile_after = client.get("/api/v1/merchants/me", headers=headers)
    assert profile_after.status_code == 200
    assert profile_after.json()["name"] == "[ERASED]"
    assert profile_after.json()["erased"] is True


@pytest.mark.parametrize("algorithm,key_length", [("HS256", 31), ("HS384", 47), ("HS512", 63)])
def test_token_signing_rejects_weak_keys(
    monkeypatch: pytest.MonkeyPatch, algorithm: str, key_length: int
) -> None:
    monkeypatch.setenv("JWT_ALGORITHM", algorithm)
    monkeypatch.setenv("JWT_SECRET_KEY", "x" * key_length)
    get_settings.cache_clear()
    try:
        with pytest.raises(AppError, match="invalid or too weak"):
            create_access_token(
                user_id="synthetic-user", role="merchant", tenant_id="synthetic", mfa_verified=False
            )
    finally:
        get_settings.cache_clear()
