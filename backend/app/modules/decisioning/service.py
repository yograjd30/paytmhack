"""Fail-closed credit decision engine with policy rules, risk model, and fallback mode."""

import hashlib
import json
import math
from collections.abc import Callable
from statistics import median, pstdev
from typing import Any
from uuid import uuid4

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import get_logger
from app.modules.audit.service import record_audit_event
from app.modules.consent.service import require_consent
from app.modules.decisioning.models import Decision, ModelRecord
from app.modules.decisioning.repository import DecisionRepository
from app.modules.decisioning.schemas import DecisionOut
from app.modules.gap_detector.schemas import GapEventOut
from app.modules.ingestion.service import list_merchant_settlements

logger = get_logger(__name__)

RISK_MODEL_VERSION = "flex-risk-logit-v1"
FALLBACK_MODEL_VERSION = "fallback-standard-v1"

MIN_HISTORY_DAYS = 30
MIN_MEDIAN_DAILY_PAISE = 100_000  # ₹1,000/day
MIN_DRAW_PAISE = 500_000  # ₹5,000
MAX_DRAW_PAISE = 5_000_000  # ₹50,000
FALLBACK_STANDARD_DRAW_PAISE = 1_000_000  # ₹10,000 standard flat offer


def _hash_inputs(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def register_default_models(db: Session) -> None:
    """Ensure baseline model inventory records exist."""
    repo = DecisionRepository(db)
    repo.upsert_model(
        ModelRecord(
            id=str(uuid4()),
            name="Cash-Flow Quantile Forecaster",
            version="seasonal-quantile-v1",
            tier="tier_2",
            metrics={"kirana_mae_reduction_pct": 15.47, "pharmacy_mae_reduction_pct": 15.58},
            approved_by="risk-lead-synthetic",
        )
    )
    repo.upsert_model(
        ModelRecord(
            id=str(uuid4()),
            name="Behavioural Micro-Credit Risk Scorer",
            version=RISK_MODEL_VERSION,
            tier="tier_1",
            metrics={"calibration": "synthetic_logit", "features": 4},
            approved_by="risk-lead-synthetic",
        )
    )
    db.flush()


def _score_behavioural_risk(
    *,
    median_daily_paise: float,
    coeff_variation: float,
    history_days: int,
) -> tuple[int, list[str]]:
    """Compute calibrated risk probability (bps, 0..10000) and attribution reason codes."""
    reason_codes: list[str] = []
    # Higher log-odds = higher approval confidence (lower default risk)
    logit = 1.15
    if median_daily_paise >= 350_000:
        logit += 0.65
        reason_codes.append("HEALTHY_MEDIAN_TURNOVER")
    else:
        logit -= 0.15
        reason_codes.append("MODERATE_TURNOVER")

    if coeff_variation <= 0.35:
        logit += 0.55
        reason_codes.append("HIGH_WEEKDAY_STABILITY")
    else:
        logit -= 0.70
        reason_codes.append("ELEVATED_VOLATILITY")

    if history_days >= 90:
        logit += 0.40
        reason_codes.append("ESTABLISHED_SETTLEMENT_HISTORY")

    prob_good = 1.0 / (1.0 + math.exp(-logit))
    risk_bps = max(0, min(10_000, round((1.0 - prob_good) * 10_000)))
    return risk_bps, reason_codes


def evaluate_credit_decision(
    db: Session,
    *,
    merchant_id: str,
    segment: str,
    gap_event: GapEventOut,
    actor_id: str,
    actor_role: str,
    settlement_reader: Callable[[Session, str], list[int]] | None = None,
) -> DecisionOut:
    """Evaluate a credit draw decision fail-closed with kill switch and fallback support."""
    repo = DecisionRepository(db)
    settings = get_settings()

    # 1. Kill switch check (takes effect immediately)
    if not settings.ai_decisioning_enabled or repo.is_kill_switch_active(segment=segment):
        inputs_hash = _hash_inputs(
            {"merchant_id": merchant_id, "segment": segment, "mode": "fallback"}
        )
        decision = Decision(
            id=str(uuid4()),
            merchant_id=merchant_id,
            gap_event_id=gap_event.id if gap_event.gap_detected else None,
            outcome="APPROVED_FALLBACK",
            amount_paise=FALLBACK_STANDARD_DRAW_PAISE,
            reason_codes=["AI_DISABLED_FALLBACK", "STANDARD_FLAT_OFFER"],
            model_version=FALLBACK_MODEL_VERSION,
            inputs_hash=inputs_hash,
            ai_mode="FALLBACK_STANDARD",
            risk_score_bps=2500,
        )
        repo.create_decision(decision)
        record_audit_event(
            db,
            actor_id=actor_id,
            actor_role=actor_role,
            action="DECISION_FALLBACK",
            entity_type="decision",
            entity_id=decision.id,
            payload={"ai_mode": "FALLBACK_STANDARD", "amount_paise": decision.amount_paise},
        )
        db.commit()
        return DecisionOut.model_validate(decision)

    # 2. Consent check (fail closed; propagates 403 CONSENT_REQUIRED)
    require_consent(
        db,
        merchant_id=merchant_id,
        purpose="settlement_forecast",
        scope="daily_settlements",
    )

    # 3. Fail-closed AI + policy evaluation
    try:
        if settlement_reader is not None:
            amounts = settlement_reader(db, merchant_id)
        else:
            settlements = list_merchant_settlements(db, merchant_id=merchant_id, limit=365)
            amounts = [s.amount_paise for s in settlements]

        inputs_hash = _hash_inputs(
            {
                "merchant_id": merchant_id,
                "days": len(amounts),
                "gap_paise": gap_event.shortfall_paise,
                "model_version": RISK_MODEL_VERSION,
            }
        )

        # Hard policy rule: minimum history
        if len(amounts) < MIN_HISTORY_DAYS:
            return _persist_decision(
                db,
                repo=repo,
                merchant_id=merchant_id,
                gap_event=gap_event,
                outcome="DECLINED",
                amount_paise=0,
                reason_codes=["INSUFFICIENT_HISTORY_DAYS"],
                model_version=RISK_MODEL_VERSION,
                inputs_hash=inputs_hash,
                ai_mode="AI_ACTIVE",
                risk_score_bps=5000,
                actor_id=actor_id,
                actor_role=actor_role,
            )

        med = float(median(amounts))
        max_amt = max(amounts)
        sd = float(pstdev(amounts))
        cv = sd / max(1.0, med)

        # Fraud / velocity anomaly check: single day > 4.5x median
        if max_amt > 4.5 * med:
            return _persist_decision(
                db,
                repo=repo,
                merchant_id=merchant_id,
                gap_event=gap_event,
                outcome="DECLINED",
                amount_paise=0,
                reason_codes=["FRAUD_VELOCITY_SPIKE"],
                model_version=RISK_MODEL_VERSION,
                inputs_hash=inputs_hash,
                ai_mode="AI_ACTIVE",
                risk_score_bps=9000,
                actor_id=actor_id,
                actor_role=actor_role,
            )

        # Hard policy rule: minimum median daily turnover
        if med < MIN_MEDIAN_DAILY_PAISE:
            return _persist_decision(
                db,
                repo=repo,
                merchant_id=merchant_id,
                gap_event=gap_event,
                outcome="DECLINED",
                amount_paise=0,
                reason_codes=["BELOW_MIN_TURNOVER"],
                model_version=RISK_MODEL_VERSION,
                inputs_hash=inputs_hash,
                ai_mode="AI_ACTIVE",
                risk_score_bps=6500,
                actor_id=actor_id,
                actor_role=actor_role,
            )

        if not gap_event.gap_detected or gap_event.shortfall_paise <= 0:
            return _persist_decision(
                db,
                repo=repo,
                merchant_id=merchant_id,
                gap_event=gap_event,
                outcome="NO_OFFER",
                amount_paise=0,
                reason_codes=["NO_CASH_GAP_DETECTED"],
                model_version=RISK_MODEL_VERSION,
                inputs_hash=inputs_hash,
                ai_mode="AI_ACTIVE",
                risk_score_bps=1500,
                actor_id=actor_id,
                actor_role=actor_role,
            )

        risk_bps, reason_codes = _score_behavioural_risk(
            median_daily_paise=med,
            coeff_variation=cv,
            history_days=len(amounts),
        )
        if risk_bps > 4500:
            return _persist_decision(
                db,
                repo=repo,
                merchant_id=merchant_id,
                gap_event=gap_event,
                outcome="DECLINED",
                amount_paise=0,
                reason_codes=[*reason_codes, "RISK_SCORE_ABOVE_THRESHOLD"],
                model_version=RISK_MODEL_VERSION,
                inputs_hash=inputs_hash,
                ai_mode="AI_ACTIVE",
                risk_score_bps=risk_bps,
                actor_id=actor_id,
                actor_role=actor_role,
            )

        sized_paise = min(MAX_DRAW_PAISE, max(MIN_DRAW_PAISE, gap_event.shortfall_paise))
        reason_codes.append("SIZED_TO_FORECAST_GAP")
        return _persist_decision(
            db,
            repo=repo,
            merchant_id=merchant_id,
            gap_event=gap_event,
            outcome="APPROVED",
            amount_paise=sized_paise,
            reason_codes=reason_codes,
            model_version=RISK_MODEL_VERSION,
            inputs_hash=inputs_hash,
            ai_mode="AI_ACTIVE",
            risk_score_bps=risk_bps,
            actor_id=actor_id,
            actor_role=actor_role,
        )
    except Exception as exc:
        logger.error("decision_engine_exception_fail_closed", error_type=type(exc).__name__)
        return _persist_decision(
            db,
            repo=repo,
            merchant_id=merchant_id,
            gap_event=gap_event,
            outcome="NO_OFFER",
            amount_paise=0,
            reason_codes=["DECISION_ENGINE_ERROR_FAIL_CLOSED"],
            model_version=RISK_MODEL_VERSION,
            inputs_hash=_hash_inputs({"merchant_id": merchant_id, "error": type(exc).__name__}),
            ai_mode="AI_ERROR_FAIL_CLOSED",
            risk_score_bps=10_000,
            actor_id=actor_id,
            actor_role=actor_role,
        )


def _persist_decision(
    db: Session,
    *,
    repo: DecisionRepository,
    merchant_id: str,
    gap_event: GapEventOut,
    outcome: str,
    amount_paise: int,
    reason_codes: list[str],
    model_version: str,
    inputs_hash: str,
    ai_mode: str,
    risk_score_bps: int,
    actor_id: str,
    actor_role: str,
) -> DecisionOut:
    decision = Decision(
        id=str(uuid4()),
        merchant_id=merchant_id,
        gap_event_id=gap_event.id if gap_event.gap_detected else None,
        outcome=outcome,
        amount_paise=amount_paise,
        reason_codes=reason_codes,
        model_version=model_version,
        inputs_hash=inputs_hash,
        ai_mode=ai_mode,
        risk_score_bps=risk_score_bps,
    )
    repo.create_decision(decision)
    record_audit_event(
        db,
        actor_id=actor_id,
        actor_role=actor_role,
        action="DECISION_EVALUATED",
        entity_type="decision",
        entity_id=decision.id,
        payload={
            "outcome": outcome,
            "amount_paise": amount_paise,
            "model_version": model_version,
            "reason_codes": reason_codes,
        },
    )
    db.commit()
    return DecisionOut.model_validate(decision)
