"""Pydantic schemas for audit log API."""

from pydantic import BaseModel, ConfigDict


class AuditEntryOut(BaseModel):
    """Serialized audit log entry."""

    model_config = ConfigDict(from_attributes=True)

    seq: int
    id: str
    actor_id: str
    actor_role: str
    action: str
    entity_type: str
    entity_id: str
    payload_hash: str
    prev_hash: str
    hash: str
    created_at_iso: str


class AuditVerifyOut(BaseModel):
    """Result of verifying the audit hash chain."""

    valid: bool
    checked_count: int
    broken_seq: int | None = None
    reason: str | None = None
