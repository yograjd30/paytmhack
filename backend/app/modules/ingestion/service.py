"""Consent-aware settlement ingestion service."""

from datetime import date
from uuid import uuid4

from sqlalchemy.orm import Session

from app.adapters.paytm_settlements_mock import fetch_mock_settlements
from app.modules.audit.service import record_audit_event
from app.modules.consent.service import require_consent
from app.modules.ingestion.models import Settlement
from app.modules.ingestion.repository import IngestionRepository
from app.modules.ingestion.schemas import IngestResultOut, SettlementOut
from ml.simulate.settlements import MerchantArchetype

SETTLEMENT_PURPOSE = "settlement_forecast"
SETTLEMENT_SCOPE = "daily_settlements"


def ingest_settlements_from_mock(
    db: Session,
    *,
    merchant_id: str,
    archetype: MerchantArchetype,
    actor_id: str,
    actor_role: str,
    days: int = 90,
    end_date: date | None = None,
    seed: int = 42,
) -> IngestResultOut:
    """Ingest synthetic settlements only after verifying active merchant consent."""
    require_consent(
        db,
        merchant_id=merchant_id,
        purpose=SETTLEMENT_PURPOSE,
        scope=SETTLEMENT_SCOPE,
    )
    mock_rows = fetch_mock_settlements(
        merchant_id=merchant_id,
        archetype=archetype,
        days=days,
        end_date=end_date,
        seed=seed,
    )
    repo = IngestionRepository(db)
    existing = repo.existing_dates(merchant_id)
    new_rows = [
        Settlement(
            id=str(uuid4()),
            merchant_id=merchant_id,
            settlement_date=row.settlement_date,
            amount_paise=int(row.amount_paise),
            source=row.source,
            is_synthetic=row.is_synthetic,
        )
        for row in mock_rows
        if row.settlement_date not in existing
    ]
    if new_rows:
        repo.add_all(new_rows)

    record_audit_event(
        db,
        actor_id=actor_id,
        actor_role=actor_role,
        action="SETTLEMENTS_INGESTED",
        entity_type="merchant",
        entity_id=merchant_id,
        payload={"inserted_count": len(new_rows), "source": "synthetic_paytm_mock"},
    )
    db.commit()
    return IngestResultOut(
        merchant_id=merchant_id,
        inserted_count=len(new_rows),
        source="synthetic_paytm_mock",
    )


def list_merchant_settlements(
    db: Session,
    *,
    merchant_id: str,
    limit: int = 365,
) -> list[SettlementOut]:
    """Read merchant settlements only when active consent is present."""
    require_consent(
        db,
        merchant_id=merchant_id,
        purpose=SETTLEMENT_PURPOSE,
        scope=SETTLEMENT_SCOPE,
    )
    repo = IngestionRepository(db)
    return [SettlementOut.model_validate(s) for s in repo.list_for_merchant(merchant_id, limit)]
