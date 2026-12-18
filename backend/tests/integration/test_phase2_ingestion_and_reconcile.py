"""Phase 2 integration tests: synthetic generator, consent-aware ingestion, reconciliation."""

from datetime import date

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.core.db import Base
from app.core.deps import AuthenticatedActor, Role
from app.core.errors import AppError
from app.core.money import to_paise
from app.modules.consent.service import grant_consent, revoke_consent
from app.modules.identity.service import create_user_account
from app.modules.ingestion.service import (
    SETTLEMENT_PURPOSE,
    SETTLEMENT_SCOPE,
    ingest_settlements_from_mock,
    list_merchant_settlements,
)
from app.modules.ledger.schemas import AccountKind, EntryDirection, PostingLine
from app.modules.ledger.service import (
    get_or_create_account,
    post_transaction,
    reconcile_ledger_vs_expected,
)
from app.modules.merchants.service import create_merchant_profile
from ml.simulate.settlements import (
    MerchantArchetype,
    generate_settlement_series,
    generate_synthetic_merchants,
)


def test_synthetic_generator_produces_2000_merchants_by_12_months() -> None:
    """Exit criterion: generator can produce 2,000 merchants x 12 months, all labelled synthetic."""
    merchants = generate_synthetic_merchants(2000, seed=7)
    assert len(merchants) == 2000
    assert all(m.is_synthetic for m in merchants)
    assert {m.archetype for m in merchants} == {
        MerchantArchetype.KIRANA,
        MerchantArchetype.PHARMACY,
        MerchantArchetype.SMALL_WHOLESALE,
    }

    total_rows = 0
    start = date(2026, 1, 1)
    for idx, m in enumerate(merchants):
        series = generate_settlement_series(
            merchant_id=m.merchant_id,
            archetype=m.archetype,
            start_date=start,
            days=365,
            seed=100 + idx,
        )
        assert len(series) == 365
        assert series[0].is_synthetic is True
        assert series[0].source == "synthetic_paytm_mock"
        total_rows += len(series)

    assert total_rows == 2000 * 365


def test_ingestion_refuses_without_active_consent_and_reconciles(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Ingestion must fail closed without consent, succeed with consent, and reconcile."""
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
        user = create_user_account(
            db,
            email="kirana@synthetic.example.com",
            password="StrongPassword123!",
            role=Role.MERCHANT,
            tenant_id="m-kirana-1",
        )
        create_merchant_profile(
            db,
            merchant_id="m-kirana-1",
            user_id=user.id,
            name="Synthetic Kirana Store",
            segment="kirana",
            language="kn",
        )
        db.commit()

        actor = AuthenticatedActor(
            user_id=user.id,
            role=Role.MERCHANT,
            tenant_id="m-kirana-1",
            mfa_verified=True,
        )

        # Without consent -> refused
        with pytest.raises(AppError) as exc:
            ingest_settlements_from_mock(
                db,
                merchant_id="m-kirana-1",
                archetype=MerchantArchetype.KIRANA,
                actor_id=actor.user_id,
                actor_role=actor.role.value,
                days=30,
            )
        assert exc.value.code == "CONSENT_REQUIRED"

        # Grant consent -> ingestion succeeds
        consent = grant_consent(
            db,
            actor=actor,
            purpose=SETTLEMENT_PURPOSE,
            scope=SETTLEMENT_SCOPE,
            ttl_days=90,
        )
        res = ingest_settlements_from_mock(
            db,
            merchant_id="m-kirana-1",
            archetype=MerchantArchetype.KIRANA,
            actor_id=actor.user_id,
            actor_role=actor.role.value,
            days=30,
        )
        assert res.inserted_count == 30
        assert len(list_merchant_settlements(db, merchant_id="m-kirana-1")) == 30

        # Revoke consent -> subsequent read fails
        revoke_consent(db, actor=actor, consent_id=consent.id)
        with pytest.raises(AppError) as exc2:
            list_merchant_settlements(db, merchant_id="m-kirana-1")
        assert exc2.value.code == "CONSENT_REQUIRED"

        # Ledger reconciliation check
        lender = get_or_create_account(
            db, owner_type="lender", owner_id="lender-1", kind=AccountKind.LENDER
        )
        merchant = get_or_create_account(
            db, owner_type="merchant", owner_id="m-kirana-1", kind=AccountKind.MERCHANT
        )
        post_transaction(
            db,
            idempotency_key="disb-rec-1",
            event_type="LOAN_DISBURSAL",
            reference_id="loan-rec-1",
            postings=[
                PostingLine(
                    account_id=lender.id,
                    direction=EntryDirection.DEBIT,
                    amount_paise=to_paise(1_500_000),
                ),
                PostingLine(
                    account_id=merchant.id,
                    direction=EntryDirection.CREDIT,
                    amount_paise=to_paise(1_500_000),
                ),
            ],
        )
        post_transaction(
            db,
            idempotency_key="rep-rec-1",
            event_type="LOAN_REPAYMENT",
            reference_id="loan-rec-1",
            postings=[
                PostingLine(
                    account_id=merchant.id,
                    direction=EntryDirection.DEBIT,
                    amount_paise=to_paise(40_000),
                ),
                PostingLine(
                    account_id=lender.id,
                    direction=EntryDirection.CREDIT,
                    amount_paise=to_paise(40_000),
                ),
            ],
        )
        db.commit()

        matched_report = reconcile_ledger_vs_expected(
            db,
            expected_disbursed_paise=to_paise(1_500_000),
            expected_repaid_paise=to_paise(40_000),
        )
        assert matched_report.matched is True
        assert matched_report.disbursal_diff_paise == 0
        assert matched_report.repayment_diff_paise == 0

    Base.metadata.drop_all(bind=engine)
    get_settings.cache_clear()
