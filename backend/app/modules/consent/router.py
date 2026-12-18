"""Consent and privacy HTTP router."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import AuthenticatedActor, Permission, require_permission
from app.modules.consent.schemas import (
    ConsentOut,
    GrantConsentRequest,
    PrivacyEraseOut,
    PrivacyExportOut,
)
from app.modules.consent.service import (
    erase_merchant_privacy_data,
    export_merchant_privacy_data,
    grant_consent,
    list_consents,
    revoke_consent,
)

router = APIRouter(prefix="/api/v1", tags=["consent-privacy"])


@router.get("/consents", response_model=list[ConsentOut])
def get_my_consents(
    actor: AuthenticatedActor = Depends(require_permission(Permission.CONSENT_READ_OWN)),
    db: Session = Depends(get_db),
) -> list[ConsentOut]:
    """List consent records for the authenticated merchant."""
    return list_consents(db, actor=actor)


@router.post("/consents", response_model=ConsentOut, status_code=201)
def create_my_consent(
    body: GrantConsentRequest,
    actor: AuthenticatedActor = Depends(require_permission(Permission.CONSENT_WRITE_OWN)),
    db: Session = Depends(get_db),
) -> ConsentOut:
    """Grant a purpose-bound consent."""
    return grant_consent(
        db,
        actor=actor,
        purpose=body.purpose,
        scope=body.scope,
        ttl_days=body.ttl_days,
    )


@router.post("/consents/{consent_id}/revoke", response_model=ConsentOut)
def revoke_my_consent(
    consent_id: str,
    actor: AuthenticatedActor = Depends(require_permission(Permission.CONSENT_WRITE_OWN)),
    db: Session = Depends(get_db),
) -> ConsentOut:
    """Revoke an active consent immediately."""
    return revoke_consent(db, actor=actor, consent_id=consent_id)


@router.get("/privacy/export", response_model=PrivacyExportOut)
def privacy_export(
    actor: AuthenticatedActor = Depends(require_permission(Permission.PRIVACY_EXPORT_OWN)),
    db: Session = Depends(get_db),
) -> PrivacyExportOut:
    """Export merchant PII and consent history."""
    return export_merchant_privacy_data(db, actor=actor)


@router.post("/privacy/erase", response_model=PrivacyEraseOut)
def privacy_erase(
    actor: AuthenticatedActor = Depends(require_permission(Permission.PRIVACY_ERASE_OWN)),
    db: Session = Depends(get_db),
) -> PrivacyEraseOut:
    """Anonymize merchant PII and revoke all active consents."""
    return erase_merchant_privacy_data(db, actor=actor)
