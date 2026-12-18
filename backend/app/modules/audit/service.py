"""Audit log service: append hash-chained entries and verify chain integrity."""

import hashlib
import json
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from sqlalchemy.orm import Session

from app.modules.audit.models import AuditLog
from app.modules.audit.repository import AuditRepository
from app.modules.audit.schemas import AuditEntryOut, AuditVerifyOut

GENESIS_HASH = "0" * 64


def compute_payload_hash(payload: dict[str, Any] | None) -> str:
    """Compute canonical SHA-256 hash of a non-PII event metadata dict."""
    canonical = json.dumps(payload or {}, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def compute_entry_hash(
    *,
    actor_id: str,
    actor_role: str,
    action: str,
    entity_type: str,
    entity_id: str,
    payload_hash: str,
    prev_hash: str,
    created_at_iso: str,
) -> str:
    """Compute the SHA-256 link hash for an audit log entry."""
    material = "|".join(
        [
            actor_id,
            actor_role,
            action,
            entity_type,
            entity_id,
            payload_hash,
            prev_hash,
            created_at_iso,
        ]
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def record_audit_event(
    db: Session,
    *,
    actor_id: str,
    actor_role: str,
    action: str,
    entity_type: str,
    entity_id: str,
    payload: dict[str, Any] | None = None,
) -> AuditLog:
    """Append a hash-chained audit entry inside the caller's transaction."""
    repo = AuditRepository(db)
    latest = repo.get_latest()
    prev_hash = latest.hash if latest is not None else GENESIS_HASH
    created_at_iso = datetime.now(UTC).isoformat()
    payload_hash = compute_payload_hash(payload)
    entry_hash = compute_entry_hash(
        actor_id=actor_id,
        actor_role=actor_role,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        payload_hash=payload_hash,
        prev_hash=prev_hash,
        created_at_iso=created_at_iso,
    )
    entry = AuditLog(
        id=str(uuid4()),
        actor_id=actor_id,
        actor_role=actor_role,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        payload_hash=payload_hash,
        prev_hash=prev_hash,
        hash=entry_hash,
        created_at_iso=created_at_iso,
    )
    return repo.create(entry)


def verify_audit_chain(db: Session) -> AuditVerifyOut:
    """Verify the entire audit log hash chain from genesis to head."""
    repo = AuditRepository(db)
    entries = repo.list_all_ordered()
    expected_prev = GENESIS_HASH

    for entry in entries:
        if entry.prev_hash != expected_prev:
            return AuditVerifyOut(
                valid=False,
                checked_count=len(entries),
                broken_seq=entry.seq,
                reason="prev_hash_mismatch",
            )
        recomputed = compute_entry_hash(
            actor_id=entry.actor_id,
            actor_role=entry.actor_role,
            action=entry.action,
            entity_type=entry.entity_type,
            entity_id=entry.entity_id,
            payload_hash=entry.payload_hash,
            prev_hash=entry.prev_hash,
            created_at_iso=entry.created_at_iso,
        )
        if entry.hash != recomputed:
            return AuditVerifyOut(
                valid=False,
                checked_count=len(entries),
                broken_seq=entry.seq,
                reason="entry_hash_mismatch",
            )
        expected_prev = entry.hash

    return AuditVerifyOut(valid=True, checked_count=len(entries))


def list_recent_audit_entries(db: Session, limit: int = 100) -> list[AuditEntryOut]:
    """Return recent audit entries as schemas."""
    repo = AuditRepository(db)
    return [AuditEntryOut.model_validate(item) for item in repo.list_recent(limit=limit)]
