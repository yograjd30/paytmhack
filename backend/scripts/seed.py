"""Deterministic synthetic demo seeder for Flex Line.

Seeds Ramesh's synthetic kirana, ops/risk/lender users, consent, 90 days of
synthetic settlements, 14-day forecast, gap event, credit decision, and KFS offer.
All credentials and data are synthetic and for non-production demo use only.
"""

import os
from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.core.db import Base, get_engine, get_session_factory
from app.core.deps import AuthenticatedActor, Role
from app.core.security import generate_totp_secret
from app.modules.consent.service import grant_consent
from app.modules.decisioning.service import evaluate_credit_decision, register_default_models
from app.modules.forecasting.service import generate_and_store_forecast
from app.modules.gap_detector.schemas import SupplierObligation
from app.modules.gap_detector.service import detect_cash_gap
from app.modules.identity.repository import IdentityRepository
from app.modules.identity.service import create_user_account
from app.modules.ingestion.service import (
    SETTLEMENT_PURPOSE,
    SETTLEMENT_SCOPE,
    ingest_settlements_from_mock,
)
from app.modules.merchants.service import create_merchant_profile
from app.modules.offers.service import create_offer_from_decision
from ml.simulate.settlements import MerchantArchetype


def seed_demo_data(db: Session) -> dict[str, str]:
    """Seed synthetic demo data idempotently and return summary IDs."""
    register_default_models(db)
    id_repo = IdentityRepository(db)

    from app.core.security import hash_identifier

    ramesh_email = "ramesh.demo@synthetic.example.com"
    if id_repo.get_user_by_email_hash(hash_identifier(ramesh_email)) is None:
        ramesh_user = create_user_account(
            db,
            email=ramesh_email,
            password=os.environ.get("DEMO_MERCHANT_PASSWORD", "DemoMerchant123!"),
            role=Role.MERCHANT,
            tenant_id="syn-m-00001",
        )
        create_merchant_profile(
            db,
            merchant_id="syn-m-00001",
            user_id=ramesh_user.id,
            name="Ramesh Synthetic Kirana",
            segment="kirana",
            language="kn",
        )
        create_user_account(
            db,
            email="ops.demo@synthetic.example.com",
            password=os.environ.get("DEMO_OPS_PASSWORD", "DemoOps123!"),
            role=Role.OPS,
            tenant_id="internal",
            mfa_secret=generate_totp_secret(),
        )
        create_user_account(
            db,
            email="risk.demo@synthetic.example.com",
            password=os.environ.get("DEMO_RISK_PASSWORD", "DemoRisk123!"),
            role=Role.RISK,
            tenant_id="internal",
            mfa_secret=generate_totp_secret(),
        )
        create_user_account(
            db,
            email="lender.demo@synthetic.example.com",
            password=os.environ.get("DEMO_LENDER_PASSWORD", "DemoLender123!"),
            role=Role.LENDER,
            tenant_id="internal",
        )
        db.commit()

        actor = AuthenticatedActor(
            user_id=ramesh_user.id,
            role=Role.MERCHANT,
            tenant_id="syn-m-00001",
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
            merchant_id="syn-m-00001",
            archetype=MerchantArchetype.KIRANA,
            actor_id=actor.user_id,
            actor_role=actor.role.value,
            days=90,
            end_date=date.today(),
            seed=42,
        )
        forecast = generate_and_store_forecast(
            db,
            merchant_id="syn-m-00001",
            actor_id=actor.user_id,
            actor_role=actor.role.value,
        )
        gap = detect_cash_gap(
            db,
            forecast=forecast,
            opening_cash_paise=200_000,
            obligations=[
                SupplierObligation(
                    due_date=date.today() + timedelta(days=3),
                    amount_paise=2_500_000,
                    label="Thursday Distributor Payment",
                )
            ],
        )
        decision = evaluate_credit_decision(
            db,
            merchant_id="syn-m-00001",
            segment="kirana",
            gap_event=gap,
            actor_id=actor.user_id,
            actor_role=actor.role.value,
        )
        offer = create_offer_from_decision(
            db,
            decision=decision,
            actor_id=actor.user_id,
            actor_role=actor.role.value,
        )
        return {
            "merchant_id": "syn-m-00001",
            "forecast_id": forecast.id,
            "decision_id": decision.id,
            "offer_id": offer.id,
        }
    return {"merchant_id": "syn-m-00001", "status": "already_seeded"}


if __name__ == "__main__":
    os.environ.setdefault("JWT_SECRET_KEY", "local-demo-only-jwt-secret-key-32-bytes")
    os.environ.setdefault("PII_ENCRYPTION_KEY", "local-demo-only-pii-key-32-bytes")
    engine = get_engine()
    if engine.dialect.name == "sqlite":
        Base.metadata.create_all(bind=engine)
    session_factory = get_session_factory()
    with session_factory() as session:
        result = seed_demo_data(session)
        print("Seeded synthetic demo:", result)
