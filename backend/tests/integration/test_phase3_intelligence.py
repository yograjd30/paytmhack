"""Phase 3 tests: forecast backtest, gap detector, decisioning, fallback, fail-closed."""

from datetime import date, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.core.db import Base
from app.core.deps import AuthenticatedActor, Role
from app.modules.consent.service import grant_consent
from app.modules.decisioning.models import KillSwitch
from app.modules.decisioning.service import (
    FALLBACK_STANDARD_DRAW_PAISE,
    evaluate_credit_decision,
    register_default_models,
)
from app.modules.forecasting.service import generate_and_store_forecast
from app.modules.gap_detector.schemas import SupplierObligation
from app.modules.gap_detector.service import detect_cash_gap
from app.modules.identity.service import create_user_account
from app.modules.ingestion.service import (
    SETTLEMENT_PURPOSE,
    SETTLEMENT_SCOPE,
    ingest_settlements_from_mock,
)
from app.modules.merchants.service import create_merchant_profile
from ml.evaluate.backtest import run_backtest
from ml.simulate.settlements import MerchantArchetype


def test_forecast_backtest_beats_naive_baseline_across_all_archetypes() -> None:
    """Exit criterion: seasonal quantile forecast beats naive 7-day baseline."""
    results = run_backtest(merchants_per_archetype=10)
    assert len(results) == 3
    for r in results:
        assert r.model_mae_paise < r.naive_mae_paise
        assert r.improvement_pct > 5.0


def test_decisioning_happy_path_fallback_and_fail_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Exit criteria: reason codes & model version, AI-off fallback, exception fail-closed."""
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-jwt-secret-key-at-least-32-bytes")
    monkeypatch.setenv("PII_ENCRYPTION_KEY", "test-only-pii-encryption-key-32-bytes")
    get_settings.cache_clear()

    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session_local = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    with session_local() as db:
        register_default_models(db)
        user = create_user_account(
            db,
            email="ramesh.phase3@synthetic.example.com",
            password="StrongPassword123!",
            role=Role.MERCHANT,
            tenant_id="m-ramesh-3",
        )
        create_merchant_profile(
            db,
            merchant_id="m-ramesh-3",
            user_id=user.id,
            name="Ramesh Synthetic Kirana",
            segment="kirana",
            language="kn",
        )
        db.commit()

        actor = AuthenticatedActor(
            user_id=user.id,
            role=Role.MERCHANT,
            tenant_id="m-ramesh-3",
            mfa_verified=True,
        )
        grant_consent(
            db,
            actor=actor,
            purpose=SETTLEMENT_PURPOSE,
            scope=SETTLEMENT_SCOPE,
            ttl_days=90,
        )
        ingest_settlements_from_mock(
            db,
            merchant_id="m-ramesh-3",
            archetype=MerchantArchetype.KIRANA,
            actor_id=actor.user_id,
            actor_role=actor.role.value,
            days=90,
            end_date=date(2026, 6, 1),
            seed=42,
        )

        forecast = generate_and_store_forecast(
            db,
            merchant_id="m-ramesh-3",
            actor_id=actor.user_id,
            actor_role=actor.role.value,
        )
        assert len(forecast.points) == 14
        assert all(p.p10_paise <= p.p50_paise <= p.p90_paise for p in forecast.points)

        # Distributor payment due in 3 days creates a cash gap
        due_day = forecast.points[2].forecast_date
        gap = detect_cash_gap(
            db,
            forecast=forecast,
            opening_cash_paise=200_000,
            obligations=[
                SupplierObligation(
                    due_date=due_day,
                    amount_paise=2_500_000,
                    label="Weekly distributor invoice",
                )
            ],
        )
        assert gap.gap_detected is True
        assert gap.shortfall_paise > 0

        # 1. Happy path AI decision
        decision = evaluate_credit_decision(
            db,
            merchant_id="m-ramesh-3",
            segment="kirana",
            gap_event=gap,
            actor_id=actor.user_id,
            actor_role=actor.role.value,
        )
        assert decision.outcome == "APPROVED"
        assert decision.ai_mode == "AI_ACTIVE"
        assert decision.model_version == "flex-risk-logit-v1"
        assert "SIZED_TO_FORECAST_GAP" in decision.reason_codes
        assert 500_000 <= decision.amount_paise <= 5_000_000

        # 2. Exception in decisioning -> fail closed (NO_OFFER)
        def _boom(_db: Session, _mid: str) -> list[int]:
            raise RuntimeError("Simulated ML failure")

        err_decision = evaluate_credit_decision(
            db,
            merchant_id="m-ramesh-3",
            segment="kirana",
            gap_event=gap,
            actor_id=actor.user_id,
            actor_role=actor.role.value,
            settlement_reader=_boom,
        )
        assert err_decision.outcome == "NO_OFFER"
        assert err_decision.amount_paise == 0
        assert "DECISION_ENGINE_ERROR_FAIL_CLOSED" in err_decision.reason_codes

        # 3. Velocity fraud spike -> declined
        def _spike(_db: Session, _mid: str) -> list[int]:
            return [400_000] * 40 + [3_000_000]

        fraud_decision = evaluate_credit_decision(
            db,
            merchant_id="m-ramesh-3",
            segment="kirana",
            gap_event=gap,
            actor_id=actor.user_id,
            actor_role=actor.role.value,
            settlement_reader=_spike,
        )
        assert fraud_decision.outcome == "DECLINED"
        assert "FRAUD_VELOCITY_SPIKE" in fraud_decision.reason_codes

        # 4. Kill switch active -> standard flat daily-installment fallback offer
        db.add(
            KillSwitch(
                id="ks-1",
                scope="global",
                enabled=True,
                requested_by="ops-1",
                approved_by="risk-1",
            )
        )
        db.commit()

        fallback_decision = evaluate_credit_decision(
            db,
            merchant_id="m-ramesh-3",
            segment="kirana",
            gap_event=gap,
            actor_id=actor.user_id,
            actor_role=actor.role.value,
        )
        assert fallback_decision.outcome == "APPROVED_FALLBACK"
        assert fallback_decision.ai_mode == "FALLBACK_STANDARD"
        assert fallback_decision.amount_paise == FALLBACK_STANDARD_DRAW_PAISE
        assert "AI_DISABLED_FALLBACK" in fallback_decision.reason_codes

        # No-gap check when opening cash is high
        no_gap = detect_cash_gap(
            db,
            forecast=forecast,
            opening_cash_paise=10_000_000,
            obligations=[
                SupplierObligation(due_date=due_day + timedelta(days=1), amount_paise=100_000)
            ],
        )
        assert no_gap.gap_detected is False
        assert no_gap.shortfall_paise == 0

    Base.metadata.drop_all(bind=engine)
    get_settings.cache_clear()
