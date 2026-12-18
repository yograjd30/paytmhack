"""Explainer HTTP router."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import AuthenticatedActor, Permission, require_permission
from app.modules.explainer.schemas import ExplainerOutput, ExplainOfferRequest
from app.modules.explainer.service import explain_offer

router = APIRouter(prefix="/api/v1/explain", tags=["explainer"])


@router.post("/offer/{offer_id}", response_model=ExplainerOutput)
def explain_my_offer(
    offer_id: str,
    body: ExplainOfferRequest,
    actor: AuthenticatedActor = Depends(require_permission(Permission.MERCHANT_READ_OWN)),
    db: Session = Depends(get_db),
) -> ExplainerOutput:
    """Return a plain-language, PII-scrubbed explanation for an offer."""
    return explain_offer(
        db,
        actor=actor,
        offer_id=offer_id,
        language=body.language,
        merchant_note=body.merchant_note,
    )
