"""Offer generation and Key Fact Statement (KFS) service."""

from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from uuid import uuid4

from sqlalchemy.orm import Session

from app.core.deps import AuthenticatedActor, enforce_tenant_access
from app.core.errors import AppError
from app.core.money import Paise, format_inr, to_paise
from app.modules.audit.service import record_audit_event
from app.modules.decisioning.schemas import DecisionOut
from app.modules.offers.models import Offer
from app.modules.offers.repository import OfferRepository
from app.modules.offers.schemas import KeyFactStatement, OfferOut

DEFAULT_APR_BPS = 2400  # 24.00% p.a. fixed APR
DEFAULT_BASE_TENOR_DAYS = 30
DEFAULT_MAX_TENOR_DAYS = 45
DEFAULT_REPAY_PCT_BPS = 1000  # 10% of daily settlement
DEFAULT_DAILY_CAP_PAISE = 60_000  # ₹600/day cap
DEFAULT_PAUSE_THRESHOLD_PAISE = 120_000  # ₹1,200/day slow-day pause threshold
COOLING_OFF_HOURS = 24


def _compute_interest_paise(principal_paise: int, apr_bps: int, days: int) -> int:
    raw = (
        Decimal(principal_paise)
        * Decimal(apr_bps)
        * Decimal(days)
        / (Decimal(10_000) * Decimal(365))
    )
    return int(raw.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def create_offer_from_decision(
    db: Session,
    *,
    decision: DecisionOut,
    actor_id: str,
    actor_role: str,
    apr_bps: int = DEFAULT_APR_BPS,
    base_tenor_days: int = DEFAULT_BASE_TENOR_DAYS,
    max_tenor_days: int = DEFAULT_MAX_TENOR_DAYS,
    repay_pct_bps: int = DEFAULT_REPAY_PCT_BPS,
    daily_cap_paise: int = DEFAULT_DAILY_CAP_PAISE,
    pause_threshold_paise: int = DEFAULT_PAUSE_THRESHOLD_PAISE,
) -> OfferOut:
    """Create a KFS-backed offer from an approved (or fallback) decision."""
    if decision.outcome not in ("APPROVED", "APPROVED_FALLBACK") or decision.amount_paise <= 0:
        raise AppError(
            code="OFFER_NOT_ELIGIBLE",
            message="Cannot create an offer from a non-approved decision.",
            status_code=422,
        )

    is_fallback = decision.ai_mode == "FALLBACK_STANDARD"
    eff_repay_pct = 0 if is_fallback else repay_pct_bps
    eff_pause = 0 if is_fallback else pause_threshold_paise

    total_interest = _compute_interest_paise(decision.amount_paise, apr_bps, base_tenor_days)
    cost_per_day = max(100, total_interest // base_tenor_days)
    total_repayable = decision.amount_paise + total_interest

    schedule_summary = (
        f"Standard flat daily installment of {format_inr(Paise(daily_cap_paise))}."
        if is_fallback
        else (
            f"{repay_pct_bps / 100:.0f}% of daily sales, capped at "
            f"{format_inr(Paise(daily_cap_paise))}/day; pauses if sales < "
            f"{format_inr(Paise(pause_threshold_paise))}."
        )
    )

    kfs = KeyFactStatement(
        principal_paise=decision.amount_paise,
        total_repayable_paise=total_repayable,
        total_interest_paise=total_interest,
        cost_per_day_paise=cost_per_day,
        apr_bps=apr_bps,
        processing_fee_paise=0,
        base_tenor_days=base_tenor_days,
        max_tenor_days=max_tenor_days,
        repay_pct_bps=eff_repay_pct,
        daily_cap_paise=daily_cap_paise,
        pause_threshold_paise=eff_pause,
        cooling_off_hours=COOLING_OFF_HOURS,
        grievance_contact="grievance-synthetic@flexline.example.com",
        schedule_rule_summary=schedule_summary,
    )

    offer = Offer(
        id=str(uuid4()),
        merchant_id=decision.merchant_id,
        decision_id=decision.id,
        principal_paise=to_paise(decision.amount_paise),
        apr_bps=apr_bps,
        total_cost_paise=total_interest,
        cost_per_day_paise=cost_per_day,
        base_tenor_days=base_tenor_days,
        max_tenor_days=max_tenor_days,
        repay_pct_bps=eff_repay_pct,
        daily_cap_paise=daily_cap_paise,
        pause_threshold_paise=eff_pause,
        kfs_json=kfs.model_dump(mode="json"),
        status="OFFERED",
        expires_at=datetime.now(UTC) + timedelta(days=3),
    )
    repo = OfferRepository(db)
    repo.create(offer)
    record_audit_event(
        db,
        actor_id=actor_id,
        actor_role=actor_role,
        action="OFFER_CREATED",
        entity_type="offer",
        entity_id=offer.id,
        payload={"principal_paise": offer.principal_paise, "apr_bps": apr_bps},
    )
    db.commit()
    return OfferOut.model_validate(offer)


def list_merchant_offers(db: Session, *, actor: AuthenticatedActor) -> list[OfferOut]:
    """List offers for the authenticated merchant."""
    repo = OfferRepository(db)
    return [OfferOut.model_validate(o) for o in repo.list_for_merchant(actor.tenant_id)]


def get_offer_for_actor(db: Session, *, actor: AuthenticatedActor, offer_id: str) -> Offer:
    """Fetch an offer and enforce tenant ownership."""
    repo = OfferRepository(db)
    offer = repo.get_by_id(offer_id)
    if offer is None:
        raise AppError(code="NOT_FOUND", message="Offer not found.", status_code=404)
    enforce_tenant_access(actor, offer.merchant_id)
    return offer


def decline_offer(db: Session, *, actor: AuthenticatedActor, offer_id: str) -> OfferOut:
    """Decline an active offer."""
    offer = get_offer_for_actor(db, actor=actor, offer_id=offer_id)
    if offer.status != "OFFERED":
        raise AppError(
            code="INVALID_STATE_TRANSITION",
            message=f"Cannot decline offer in status {offer.status}.",
            status_code=409,
        )
    offer.status = "DECLINED"
    record_audit_event(
        db,
        actor_id=actor.user_id,
        actor_role=actor.role.value,
        action="OFFER_DECLINED",
        entity_type="offer",
        entity_id=offer.id,
    )
    db.commit()
    return OfferOut.model_validate(offer)
