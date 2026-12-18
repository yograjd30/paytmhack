"""Phase 4 tests: offers/KFS, loan state machine, cooling-off cancel, worked-example repayment."""

from collections.abc import Generator
from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from hypothesis import given, settings
from hypothesis import strategies as st
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.core.db import Base, get_db
from app.core.deps import AuthenticatedActor, Role
from app.core.errors import AppError
from app.core.money import to_paise
from app.main import create_app
from app.modules.decisioning.schemas import DecisionOut
from app.modules.identity.service import create_user_account
from app.modules.loans.models import Loan
from app.modules.loans.schemas import LoanState
from app.modules.loans.service import (
    accept_offer_and_create_loan,
    cancel_loan_in_cooling_off,
    disburse_loan,
    validate_and_transition,
)
from app.modules.merchants.service import create_merchant_profile
from app.modules.offers.service import create_offer_from_decision
from app.modules.repayment.service import calculate_daily_due, process_daily_repayment


@pytest.fixture()
def phase4_env(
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
    session_local = sessionmaker(
        bind=engine, autocommit=False, autoflush=False, expire_on_commit=False
    )

    app = create_app()

    def _override_db() -> Generator[Session, None, None]:
        db = session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as client:
        yield client, session_local

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    get_settings.cache_clear()


def test_worked_example_repayment_rules() -> None:
    """Exit criterion: passes worked-example tests from architecture.md section 7."""
    # Settlement 4,000 (400,000 paise), 10% (1000 bps), cap 600 (60,000) -> due 400 (40,000)
    due1, paused1, _ = calculate_daily_due(
        settlement_paise=to_paise(400_000),
        repay_pct_bps=1000,
        daily_cap_paise=to_paise(60_000),
        pause_threshold_paise=to_paise(120_000),
        outstanding_total_paise=to_paise(1_500_000),
        extension_days_used=0,
        max_extension_days=15,
    )
    assert due1 == to_paise(40_000)
    assert paused1 is False

    # Settlement 900 (90,000 paise) < pause_threshold 1,200 (120,000) -> due 0, PAUSED
    due2, paused2, _ = calculate_daily_due(
        settlement_paise=to_paise(90_000),
        repay_pct_bps=1000,
        daily_cap_paise=to_paise(60_000),
        pause_threshold_paise=to_paise(120_000),
        outstanding_total_paise=to_paise(1_500_000),
        extension_days_used=0,
        max_extension_days=15,
    )
    assert due2 == to_paise(0)
    assert paused2 is True

    # High settlement 10,000 (1,000,000) is capped at 600 (60,000)
    due3, paused3, _ = calculate_daily_due(
        settlement_paise=to_paise(1_000_000),
        repay_pct_bps=1000,
        daily_cap_paise=to_paise(60_000),
        pause_threshold_paise=to_paise(120_000),
        outstanding_total_paise=to_paise(1_500_000),
        extension_days_used=0,
        max_extension_days=15,
    )
    assert due3 == to_paise(60_000)
    assert paused3 is False


@given(
    settlements=st.lists(st.integers(min_value=10_000, max_value=500_000), min_size=1, max_size=40),
    max_ext=st.integers(min_value=0, max_value=15),
)
@settings(max_examples=25, deadline=None)
def test_property_extension_never_exceeds_max_tenor_days(
    settlements: list[int], max_ext: int
) -> None:
    """Exit criterion: total extension never exceeds max_tenor_days - base_tenor_days."""
    ext_used = 0
    outstanding = 1_500_000
    for s in settlements:
        due, paused, _ = calculate_daily_due(
            settlement_paise=to_paise(s),
            repay_pct_bps=1000,
            daily_cap_paise=to_paise(60_000),
            pause_threshold_paise=to_paise(120_000),
            outstanding_total_paise=to_paise(outstanding),
            extension_days_used=ext_used,
            max_extension_days=max_ext,
        )
        if paused:
            ext_used += 1
        outstanding = max(0, outstanding - int(due))
    assert ext_used <= max_ext


def test_loan_lifecycle_invalid_transitions_cooling_off_and_repayment(
    phase4_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Test offer->cooling_off->cancel, offer->disburse->repay->pause->resume, and invalid edges."""
    client, session_factory = phase4_env
    with session_factory() as db:
        user = create_user_account(
            db,
            email="ramesh.phase4@synthetic.example.com",
            password="StrongPassword123!",
            role=Role.MERCHANT,
            tenant_id="m-ramesh-4",
        )
        create_merchant_profile(
            db,
            merchant_id="m-ramesh-4",
            user_id=user.id,
            name="Ramesh Synthetic Kirana",
            segment="kirana",
            language="kn",
        )
        db.commit()

        actor = AuthenticatedActor(
            user_id=user.id,
            role=Role.MERCHANT,
            tenant_id="m-ramesh-4",
            mfa_verified=True,
        )

        # Create two offers from synthetic approved decisions
        d1 = DecisionOut(
            id="dec-1",
            merchant_id="m-ramesh-4",
            gap_event_id=None,
            outcome="APPROVED",
            amount_paise=1_500_000,
            reason_codes=["HEALTHY_MEDIAN_TURNOVER"],
            model_version="flex-risk-logit-v1",
            inputs_hash="abc",
            ai_mode="AI_ACTIVE",
            risk_score_bps=1200,
            created_at=datetime.now(UTC),
        )
        d2 = d1.model_copy(update={"id": "dec-2"})
        o1 = create_offer_from_decision(
            db, decision=d1, actor_id=actor.user_id, actor_role=actor.role.value
        )
        o2 = create_offer_from_decision(
            db, decision=d2, actor_id=actor.user_id, actor_role=actor.role.value
        )
        assert o1.kfs_json["cost_per_day_paise"] == o1.cost_per_day_paise

        # Offer 1: accept -> cooling_off -> cancel
        loan1 = accept_offer_and_create_loan(
            db, actor=actor, offer_id=o1.id, idempotency_key="acc-1"
        )
        assert loan1.state == LoanState.COOLING_OFF.value
        cancelled = cancel_loan_in_cooling_off(
            db, actor=actor, loan_id=loan1.id, idempotency_key="can-1"
        )
        assert cancelled.state == LoanState.CANCELLED.value

        # Invalid state transition: CANCELLED -> DISBURSED must fail
        loan1_row = db.get(Loan, loan1.id)
        assert loan1_row is not None
        with pytest.raises(AppError) as exc_invalid:
            validate_and_transition(
                db,
                loan=loan1_row,
                target_state=LoanState.DISBURSED,
                actor_id=actor.user_id,
                actor_role=actor.role.value,
                topic="loans.test",
            )
        assert exc_invalid.value.code == "INVALID_STATE_TRANSITION"
        db.rollback()

        # Offer 2: accept -> disburse -> repay (normal day + slow day pause + resume)
        loan2 = accept_offer_and_create_loan(
            db, actor=actor, offer_id=o2.id, idempotency_key="acc-2"
        )
        disbursed = disburse_loan(db, actor=actor, loan_id=loan2.id, idempotency_key="disb-2")
        assert disbursed.state == LoanState.REPAYING.value
        assert disbursed.disbursal_txn_id is not None

        loan2_row = db.get(Loan, loan2.id)
        assert loan2_row is not None

        # Day 1: ₹4,000 settlement -> ₹400 collected
        r1 = process_daily_repayment(
            db,
            loan=loan2_row,
            repayment_date=date(2026, 7, 1),
            settlement_paise=to_paise(400_000),
            idempotency_key="day-1",
            actor_id=actor.user_id,
            actor_role=actor.role.value,
        )
        assert r1.collected_paise == 40_000
        assert r1.status == "COLLECTED"

        # Day 2: ₹900 slow day -> PAUSED, due=0
        r2 = process_daily_repayment(
            db,
            loan=loan2_row,
            repayment_date=date(2026, 7, 2),
            settlement_paise=to_paise(90_000),
            idempotency_key="day-2",
            actor_id=actor.user_id,
            actor_role=actor.role.value,
        )
        assert r2.collected_paise == 0
        assert r2.status == "PAUSED"
        assert loan2_row.state == LoanState.PAUSED.value
        assert loan2_row.extension_days_used == 1

        # Day 3: ₹5,000 recovery -> RESUMED, ₹500 collected
        r3 = process_daily_repayment(
            db,
            loan=loan2_row,
            repayment_date=date(2026, 7, 3) + timedelta(days=0),
            settlement_paise=to_paise(500_000),
            idempotency_key="day-3",
            actor_id=actor.user_id,
            actor_role=actor.role.value,
        )
        assert r3.collected_paise == 50_000
        assert loan2_row.state == LoanState.REPAYING.value

    # Verify HTTP API endpoints require Idempotency-Key on accept
    token = client.post(
        "/api/v1/auth/login",
        json={"email": "ramesh.phase4@synthetic.example.com", "password": "StrongPassword123!"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/v1/offers", headers=headers).status_code == 200
    assert client.get("/api/v1/loans", headers=headers).status_code == 200
    missing_idem = client.post(f"/api/v1/offers/{o2.id}/accept", headers=headers)
    assert missing_idem.status_code == 422
