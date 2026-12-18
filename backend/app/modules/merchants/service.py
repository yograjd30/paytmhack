"""Merchant service."""

from sqlalchemy.orm import Session

from app.core.deps import AuthenticatedActor, enforce_tenant_access
from app.core.errors import AppError
from app.core.security import decrypt_field, encrypt_field
from app.modules.merchants.models import Merchant
from app.modules.merchants.repository import MerchantRepository
from app.modules.merchants.schemas import MerchantProfileOut


def create_merchant_profile(
    db: Session,
    *,
    merchant_id: str,
    user_id: str,
    name: str,
    segment: str,
    language: str = "en",
) -> Merchant:
    """Create a merchant record with encrypted name."""
    repo = MerchantRepository(db)
    merchant = Merchant(
        id=merchant_id,
        user_id=user_id,
        name_enc=encrypt_field(name),
        segment=segment,
        language=language,
        tenant_key=merchant_id,
    )
    return repo.create(merchant)


def get_merchant_profile(
    db: Session,
    *,
    actor: AuthenticatedActor,
    merchant_id: str,
) -> MerchantProfileOut:
    """Fetch a merchant profile, enforcing tenant ownership (IDOR protection)."""
    enforce_tenant_access(actor, merchant_id)
    repo = MerchantRepository(db)
    merchant = repo.get_by_id(merchant_id)
    if merchant is None:
        raise AppError(
            code="NOT_FOUND",
            message="Resource not found.",
            status_code=404,
        )
    name = "[ERASED]" if merchant.erased_at is not None else decrypt_field(merchant.name_enc)
    return MerchantProfileOut(
        id=merchant.id,
        name=name,
        segment=merchant.segment,
        language=merchant.language,
        erased=merchant.erased_at is not None,
    )


def erase_merchant_pii(db: Session, *, merchant_id: str) -> None:
    """Anonymize merchant PII for DPDP erasure."""
    repo = MerchantRepository(db)
    merchant = repo.get_by_id(merchant_id)
    if merchant is None:
        raise AppError(code="NOT_FOUND", message="Resource not found.", status_code=404)
    repo.mark_erased(merchant, encrypt_field("[ERASED]"))
