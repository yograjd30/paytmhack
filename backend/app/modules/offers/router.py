"""Offers HTTP router."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import AuthenticatedActor, Permission, require_permission
from app.core.idempotency import require_idempotency_key
from app.modules.loans.schemas import LoanOut
from app.modules.loans.service import accept_offer_and_create_loan
from app.modules.offers.schemas import OfferOut
from app.modules.offers.service import decline_offer, list_merchant_offers

router = APIRouter(prefix="/api/v1/offers", tags=["offers"])


@router.get("", response_model=list[OfferOut])
def get_offers(
    actor: AuthenticatedActor = Depends(require_permission(Permission.MERCHANT_READ_OWN)),
    db: Session = Depends(get_db),
) -> list[OfferOut]:
    """List offers for the authenticated merchant."""
    return list_merchant_offers(db, actor=actor)


@router.post("/{offer_id}/accept", response_model=LoanOut)
def accept_offer(
    offer_id: str,
    idempotency_key: str = Depends(require_idempotency_key),
    actor: AuthenticatedActor = Depends(require_permission(Permission.MERCHANT_READ_OWN)),
    db: Session = Depends(get_db),
) -> LoanOut:
    """Accept an offer and start cooling-off."""
    return accept_offer_and_create_loan(
        db, actor=actor, offer_id=offer_id, idempotency_key=idempotency_key
    )


@router.post("/{offer_id}/decline", response_model=OfferOut)
def decline_my_offer(
    offer_id: str,
    _idempotency_key: str = Depends(require_idempotency_key),
    actor: AuthenticatedActor = Depends(require_permission(Permission.MERCHANT_READ_OWN)),
    db: Session = Depends(get_db),
) -> OfferOut:
    """Decline an offer."""
    return decline_offer(db, actor=actor, offer_id=offer_id)
