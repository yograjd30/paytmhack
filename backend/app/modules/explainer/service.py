"""Explain-only LLM gateway service with PII scrubbing and deterministic fallback."""

import re
from collections.abc import Callable

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.deps import AuthenticatedActor
from app.core.logging import get_logger, scrub_text
from app.modules.audit.service import record_audit_event
from app.modules.decisioning.repository import DecisionRepository
from app.modules.explainer.schemas import (
    ExplainerLanguage,
    ExplainerOutboundPayload,
    ExplainerOutput,
)
from app.modules.offers.service import get_offer_for_actor

logger = get_logger(__name__)

TEMPLATE_ID = "offer_explainer_v1"

_INJECTION_PATTERNS = re.compile(
    r"(?i)(ignore\s+previous|system\s+prompt|override|approve\s+loan|change\s+amount|"
    r"bypass\s+rules|you\s+are\s+now|disregard)"
)
_NUMBER_RE = re.compile(r"\d[\d,]*")

AI_DISCLOSURES: dict[ExplainerLanguage, str] = {
    ExplainerLanguage.EN: (
        "This explanation was generated from your offer terms. A person can review it anytime."
    ),
    ExplainerLanguage.HI: (
        "यह जानकारी आपके ऑफर की शर्तों से बनाई गई है। आप कभी भी किसी व्यक्ति से इसकी समीक्षा करा सकते हैं।"
    ),
    ExplainerLanguage.KN: (
        "ಈ ವಿವರಣೆಯನ್ನು ನಿಮ್ಮ ಆಫರ್ ನಿಯಮಗಳಿಂದ ರಚಿಸಲಾಗಿದೆ. ನೀವು ಯಾವಾಗ ಬೇಕಾದರೂ ಸಿಬ್ಬಂದಿಯಿಂದ ಪರಿಶೀಲಿಸಬಹುದು."
    ),
}


def sanitize_untrusted_text(raw: str) -> str:
    """Scrub PII and neutralize prompt-injection phrases from untrusted merchant text."""
    scrubbed = scrub_text(raw[:240])
    cleaned = _INJECTION_PATTERNS.sub("[FILTERED]", scrubbed)
    return " ".join(cleaned.split())


def build_outbound_payload(
    *,
    principal_paise: int,
    cost_per_day_paise: int,
    total_repayable_paise: int,
    apr_bps: int,
    base_tenor_days: int,
    repay_pct_bps: int,
    daily_cap_paise: int,
    pause_threshold_paise: int,
    reason_codes: list[str],
    language: ExplainerLanguage,
    merchant_note: str = "",
) -> ExplainerOutboundPayload:
    """Construct a zero-PII outbound payload for the explainer."""
    return ExplainerOutboundPayload(
        template_id=TEMPLATE_ID,
        language=language,
        principal_rupees=principal_paise // 100,
        cost_per_day_rupees=cost_per_day_paise // 100,
        total_repayable_rupees=total_repayable_paise // 100,
        apr_pct=f"{apr_bps / 100:.0f}",
        base_tenor_days=base_tenor_days,
        repay_pct=repay_pct_bps // 100,
        daily_cap_rupees=daily_cap_paise // 100,
        pause_threshold_rupees=pause_threshold_paise // 100,
        reason_codes=reason_codes,
        sanitized_context=sanitize_untrusted_text(merchant_note),
    )


def render_template_explanation(
    *,
    offer_id: str,
    payload: ExplainerOutboundPayload,
) -> ExplainerOutput:
    """Deterministic plain-language templates in English, Hindi, and Kannada."""
    p = payload.principal_rupees
    c = payload.cost_per_day_rupees
    tot = payload.total_repayable_rupees
    cap = payload.daily_cap_rupees
    pct = payload.repay_pct
    pause = payload.pause_threshold_rupees
    days = payload.base_tenor_days
    lang = payload.language

    if lang == ExplainerLanguage.HI:
        headline = f"₹{p:,} प्राप्त करें — लगभग ₹{c:,} प्रति दिन"
        summary = (
            f"आपको ₹{p:,} मिलेंगे। कुल वापसी ₹{tot:,} ({days} दिन, {payload.apr_pct}% वार्षिक)। "
            f"रोज़ आपकी बिक्री का {pct}% (अधिकतम ₹{cap:,}) कटेगा। "
            f"यदि बिक्री ₹{pause:,} से कम रही, तो उस दिन किस्त रुक जाएगी।"
        )
        voice = (
            f"नमस्ते। आप ₹{p:,} का फ्लेक्स लाइन ऑफर ले सकते हैं। "
            f"इसका खर्च लगभग ₹{c:,} प्रति दिन है। कम बिक्री वाले दिन भुगतान अपने आप रुक जाएगा।"
        )
    elif lang == ExplainerLanguage.KN:
        headline = f"₹{p:,} ಪಡೆಯಿರಿ — ದಿನಕ್ಕೆ ಸುಮಾರು ₹{c:,}"
        summary = (
            f"ನಿಮಗೆ ₹{p:,} ಸಿಗುತ್ತದೆ. ಒಟ್ಟು ಮರುಪಾವತಿ ₹{tot:,} ({days} ದಿನಗಳು, {payload.apr_pct}% ವಾರ್ಷಿಕ). "
            f"ದಿನದ ಮಾರಾಟದ {pct}% (ಗರಿಷ್ಠ ₹{cap:,}) ಮಾತ್ರ ಕಡಿತವಾಗುತ್ತದೆ. "
            f"ಮಾರಾಟ ₹{pause:,} ಕ್ಕಿಂತ ಕಡಿಮೆ ಇದ್ದರೆ ಆ ದಿನ ಪಾವತಿ ನಿಲ್ಲುತ್ತದೆ."
        )
        voice = (
            f"ನಮಸ್ಕಾರ. ನಿಮಗೆ ₹{p:,} ಫ್ಲೆಕ್ಸ್ ಲೈನ್ ಆಫರ್ ಇದೆ. "
            f"ದಿನದ ವೆಚ್ಚ ಸುಮಾರು ₹{c:,}. ಕಡಿಮೆ ವ್ಯಾಪಾರದ ದಿನ ಪಾವತಿ ತಾನಾಗಿಯೇ ನಿಲ್ಲುತ್ತದೆ."
        )
    else:
        headline = f"Get ₹{p:,} — about ₹{c:,} per day"
        summary = (
            f"You receive ₹{p:,}. Total to repay is ₹{tot:,} over {days} days "
            f"({payload.apr_pct}% yearly cost). You pay {pct}% of daily sales, "
            f"capped at ₹{cap:,} per day. If sales drop below ₹{pause:,}, "
            "your payment pauses automatically for that day."
        )
        voice = (
            f"You have a Flex Line offer for {p} rupees. "
            f"It costs about {c} rupees per day. "
            f"You repay {pct} percent of daily sales, capped at {cap} rupees, "
            "and slow days pause automatically."
        )

    return ExplainerOutput(
        offer_id=offer_id,
        language=lang,
        headline=headline,
        summary=summary,
        voice_script=voice,
        ai_disclosure=AI_DISCLOSURES[lang],
        used_fallback_template=True,
        template_id=TEMPLATE_ID,
    )


def _extract_allowed_numbers(payload: ExplainerOutboundPayload) -> set[int]:
    return {
        payload.principal_rupees,
        payload.cost_per_day_rupees,
        payload.total_repayable_rupees,
        int(float(payload.apr_pct)),
        payload.base_tenor_days,
        payload.repay_pct,
        payload.daily_cap_rupees,
        payload.pause_threshold_rupees,
    }


def validate_llm_numbers(text: str, payload: ExplainerOutboundPayload) -> bool:
    """Verify every number in LLM output exists in the input payload (reject invented numbers)."""
    allowed = _extract_allowed_numbers(payload)
    for raw_num in _NUMBER_RE.findall(text):
        cleaned = int(raw_num.replace(",", ""))
        if cleaned not in allowed:
            return False
    return True


def explain_offer(
    db: Session,
    *,
    actor: AuthenticatedActor,
    offer_id: str,
    language: ExplainerLanguage,
    merchant_note: str = "",
    llm_callable: Callable[[ExplainerOutboundPayload], dict[str, str]] | None = None,
) -> ExplainerOutput:
    """Generate a plain-language offer explanation with PII scrubbing and template fallback."""
    offer = get_offer_for_actor(db, actor=actor, offer_id=offer_id)
    dec_repo = DecisionRepository(db)
    decision = dec_repo.get_decision(offer.decision_id)
    reason_codes = list(decision.reason_codes) if decision is not None else []
    kfs = offer.kfs_json

    payload = build_outbound_payload(
        principal_paise=offer.principal_paise,
        cost_per_day_paise=offer.cost_per_day_paise,
        total_repayable_paise=int(kfs.get("total_repayable_paise", offer.principal_paise)),
        apr_bps=offer.apr_bps,
        base_tenor_days=offer.base_tenor_days,
        repay_pct_bps=offer.repay_pct_bps,
        daily_cap_paise=offer.daily_cap_paise,
        pause_threshold_paise=offer.pause_threshold_paise,
        reason_codes=reason_codes,
        language=language,
        merchant_note=merchant_note,
    )

    result: ExplainerOutput | None = None
    if llm_callable is not None:
        try:
            raw_out = llm_callable(payload)
            candidate = ExplainerOutput(
                offer_id=offer.id,
                language=language,
                headline=raw_out["headline"],
                summary=raw_out["summary"],
                voice_script=raw_out["voice_script"],
                ai_disclosure=AI_DISCLOSURES[language],
                used_fallback_template=False,
                template_id=TEMPLATE_ID,
            )
            combined_text = f"{candidate.headline} {candidate.summary} {candidate.voice_script}"
            if validate_llm_numbers(combined_text, payload):
                result = candidate
            else:
                logger.warning("explainer_number_mismatch_fallback", offer_id=offer.id)
        except (
            KeyError,
            TypeError,
            ValueError,
            ValidationError,
            RuntimeError,
            TimeoutError,
        ) as exc:
            logger.warning(
                "explainer_llm_failed_fallback",
                offer_id=offer.id,
                error_type=type(exc).__name__,
            )

    if result is None:
        result = render_template_explanation(offer_id=offer.id, payload=payload)

    record_audit_event(
        db,
        actor_id=actor.user_id,
        actor_role=actor.role.value,
        action="OFFER_EXPLAINED",
        entity_type="offer",
        entity_id=offer.id,
        payload={
            "language": language.value,
            "used_fallback": result.used_fallback_template,
            "template_id": TEMPLATE_ID,
        },
    )
    db.commit()
    return result
