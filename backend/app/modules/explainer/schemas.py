"""Pydantic schemas for the explain-only gateway."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class ExplainerLanguage(StrEnum):
    """Supported merchant explanation languages."""

    EN = "en"
    HI = "hi"
    KN = "kn"


class ExplainOfferRequest(BaseModel):
    """Request to explain an offer in plain language."""

    model_config = ConfigDict(extra="forbid")

    language: ExplainerLanguage = ExplainerLanguage.EN
    merchant_note: str = Field(default="", max_length=240)


class ExplainerOutboundPayload(BaseModel):
    """Strictly scrubbed, non-PII payload sent to an LLM provider."""

    template_id: str
    language: ExplainerLanguage
    principal_rupees: int
    cost_per_day_rupees: int
    total_repayable_rupees: int
    apr_pct: str
    base_tenor_days: int
    repay_pct: int
    daily_cap_rupees: int
    pause_threshold_rupees: int
    reason_codes: list[str]
    sanitized_context: str


class ExplainerOutput(BaseModel):
    """Validated structured explanation returned to the client."""

    offer_id: str
    language: ExplainerLanguage
    headline: str
    summary: str
    voice_script: str
    ai_disclosure: str
    used_fallback_template: bool
    template_id: str
