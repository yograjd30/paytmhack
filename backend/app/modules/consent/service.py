"""Consent and DPDP privacy service."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy.orm import Session

from app.core.deps import AuthenticatedActor, enforce_tenant_access
from app.core.errors import AppError
from app.modules.audit.service import record_audit_event
from app.modules.consent.models import Consent
from app.modules.consent.repository import ConsentRepository
from app.modules.consent.schemas import ConsentOut, PrivacyEraseOut, PrivacyExportOut
from app.modules.merchants.service import erase_merchant_pii, get_merchant_profile


def grant_consent(
    db: Session,
    *,
    actor: AuthenticatedActor,
    purpose: str,
    scope: str,
    ttl_days: int = 90,
) -> ConsentOut:
    """Grant a purpose-bound, time-limited consent for the authenticated merchant."""
    now = datetime.now(UTC)
    consent = Consent(
        id=str(uuid4()),
        merchant_id=actor.tenant_id,
        purpose=purpose,
        scope=scope,
        granted_at=now,
        expires_at=now + timedelta(days=ttl_days),
    )
    repo = ConsentRepository(db)
    repo.create(consent)
    record_audit_event(
        db,
        actor_id=actor.user_id,
        actor_role=actor.role.value,
        action="CONSENT_GRANTED",
        entity_type="consent",
        entity_id=consent.id,
        payload={"purpose": purpose, "scope": scope, "ttl_days": ttl_days},
    )
    db.commit()
    return ConsentOut.model_validate(consent)


def list_consents(db: Session, *, actor: AuthenticatedActor) -> list[ConsentOut]:
    """List all consent records for the authenticated merchant."""
    repo = ConsentRepository(db)
    return [ConsentOut.model_validate(c) for c in repo.list_for_merchant(actor.tenant_id)]


def revoke_consent(
    db: Session,
    *,
    actor: AuthenticatedActor,
    consent_id: str,
) -> ConsentOut:
    """Revoke an active consent immediately (IDOR-protected)."""
    repo = ConsentRepository(db)
    consent = repo.get_by_id(consent_id)
    if consent is None:
        raise AppError(code="NOT_FOUND", message="Consent not found.", status_code=404)
    enforce_tenant_access(actor, consent.merchant_id)

    if consent.revoked_at is None:
        consent.revoked_at = datetime.now(UTC)
        record_audit_event(
            db,
            actor_id=actor.user_id,
            actor_role=actor.role.value,
            action="CONSENT_REVOKED",
            entity_type="consent",
            entity_id=consent.id,
            payload={"purpose": consent.purpose, "scope": consent.scope},
        )
        db.commit()

    return ConsentOut.model_validate(consent)


def require_consent(
    db: Session,
    *,
    merchant_id: str,
    purpose: str,
    scope: str,
) -> Consent:
    """Fail-closed consent gate checked at read time by data-consuming modules."""
    repo = ConsentRepository(db)
    active = repo.find_active(merchant_id=merchant_id, purpose=purpose, scope=scope)
    if active is None:
        raise AppError(
            code="CONSENT_REQUIRED",
            message=f"Active consent is required for {purpose} ({scope}).",
            status_code=403,
        )
    return active


def export_merchant_privacy_data(
    db: Session,
    *,
    actor: AuthenticatedActor,
) -> PrivacyExportOut:
    """Export all personal and consent data held for the authenticated merchant."""
    profile = get_merchant_profile(db, actor=actor, merchant_id=actor.tenant_id)
    consents = list_consents(db, actor=actor)
    record_audit_event(
        db,
        actor_id=actor.user_id,
        actor_role=actor.role.value,
        action="PRIVACY_EXPORT",
        entity_type="merchant",
        entity_id=actor.tenant_id,
    )
    db.commit()
    return PrivacyExportOut(
        merchant_id=actor.tenant_id,
        profile={
            "id": profile.id,
            "name": profile.name,
            "segment": profile.segment,
            "language": profile.language,
            "erased": profile.erased,
        },
        consents=consents,
    )


def erase_merchant_privacy_data(
    db: Session,
    *,
    actor: AuthenticatedActor,
) -> PrivacyEraseOut:
    """Revoke all active consents and anonymize merchant PII."""
    repo = ConsentRepository(db)
    now = datetime.now(UTC)
    revoked_count = 0
    for consent in repo.list_for_merchant(actor.tenant_id):
        if consent.revoked_at is None:
            consent.revoked_at = now
            revoked_count += 1

    erase_merchant_pii(db, merchant_id=actor.tenant_id)
    record_audit_event(
        db,
        actor_id=actor.user_id,
        actor_role=actor.role.value,
        action="PRIVACY_ERASE",
        entity_type="merchant",
        entity_id=actor.tenant_id,
        payload={"revoked_consents": revoked_count},
    )
    db.commit()
    return PrivacyEraseOut(
        merchant_id=actor.tenant_id,
        status="erased",
        revoked_consents=revoked_count,
    )
