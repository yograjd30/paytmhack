"""Merchant HTTP router."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import AuthenticatedActor, Permission, require_permission
from app.modules.forecasting.schemas import ForecastOut
from app.modules.forecasting.service import generate_and_store_forecast
from app.modules.ingestion.service import list_merchant_settlements
from app.modules.merchants.schemas import MerchantProfileOut
from app.modules.merchants.service import get_merchant_profile

router = APIRouter(prefix="/api/v1/merchants", tags=["merchants"])


@router.get("/me", response_model=MerchantProfileOut)
def get_my_merchant_profile(
    actor: AuthenticatedActor = Depends(require_permission(Permission.MERCHANT_READ_OWN)),
    db: Session = Depends(get_db),
) -> MerchantProfileOut:
    """Return the authenticated merchant's profile."""
    return get_merchant_profile(db, actor=actor, merchant_id=actor.tenant_id)


@router.get("/me/settlements")
def get_my_settlements(
    actor: AuthenticatedActor = Depends(require_permission(Permission.MERCHANT_READ_OWN)),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Read merchant settlements only when active consent is present."""
    items = list_merchant_settlements(db, merchant_id=actor.tenant_id)
    return {
        "merchant_id": actor.tenant_id,
        "items": [item.model_dump(mode="json") for item in items],
    }


@router.get("/me/forecast", response_model=ForecastOut)
def get_my_forecast(
    actor: AuthenticatedActor = Depends(require_permission(Permission.MERCHANT_READ_OWN)),
    db: Session = Depends(get_db),
) -> ForecastOut:
    """Generate and return a consent-gated 14-day settlement forecast."""
    return generate_and_store_forecast(
        db,
        merchant_id=actor.tenant_id,
        actor_id=actor.user_id,
        actor_role=actor.role.value,
    )


@router.get("/{merchant_id}", response_model=MerchantProfileOut)
def get_merchant_by_id(
    merchant_id: str,
    actor: AuthenticatedActor = Depends(require_permission(Permission.MERCHANT_READ_OWN)),
    db: Session = Depends(get_db),
) -> MerchantProfileOut:
    """Fetch a merchant profile by ID (enforces tenant isolation)."""
    return get_merchant_profile(db, actor=actor, merchant_id=merchant_id)
