"""Pydantic schemas for consent and privacy endpoints."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class GrantConsentRequest(BaseModel):
    """Request to grant purpose-bound consent."""

    model_config = ConfigDict(extra="forbid")

    purpose: str = Field(min_length=2, max_length=64)
    scope: str = Field(min_length=2, max_length=128)
    ttl_days: int = Field(default=90, ge=1, le=365)


class ConsentOut(BaseModel):
    """Serialized consent record."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    merchant_id: str
    purpose: str
    scope: str
    granted_at: datetime
    expires_at: datetime
    revoked_at: datetime | None


class PrivacyExportOut(BaseModel):
    """DPDP data export payload for a merchant."""

    merchant_id: str
    profile: dict[str, str | bool]
    consents: list[ConsentOut]


class PrivacyEraseOut(BaseModel):
    """DPDP erasure confirmation."""

    merchant_id: str
    status: str
    revoked_consents: int
