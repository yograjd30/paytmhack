"""Ops console, four-eyes kill switch, and lender read-only portfolio service."""

from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy.orm import Session

from app.core.deps import AuthenticatedActor
from app.core.errors import AppError
from app.modules.audit.service import record_audit_event
from app.modules.decisioning.models import KillSwitch
from app.modules.decisioning.repository import DecisionRepository
from app.modules.decisioning.schemas import DecisionOut, ModelInventoryOut
from app.modules.loans.schemas import LoanState
from app.modules.ops.repository import OpsRepository
from app.modules.ops.schemas import (
    KillSwitchOut,
    LenderLoanSummary,
    LenderPortfolioOut,
    PortfolioMetricsOut,
)


def get_portfolio_metrics(db: Session) -> PortfolioMetricsOut:
    """Compute portfolio health and kill-metric summary for the ops console."""
    repo = OpsRepository(db)
    dec_repo = DecisionRepository(db)
    loans = repo.list_all_loans()
    total_merchants = repo.count_merchants()

    active_states = {LoanState.DISBURSED.value, LoanState.REPAYING.value, LoanState.PAUSED.value}
    delinquent_states = {LoanState.DELINQUENT.value, LoanState.DEFAULTED.value}

    active_loans = sum(1 for ln in loans if ln.state in active_states)
    paused_loans = sum(1 for ln in loans if ln.state == LoanState.PAUSED.value)
    delinquent_loans = sum(1 for ln in loans if ln.state in delinquent_states)
    total_disbursed = sum(ln.principal_paise for ln in loans)
    total_outstanding = sum(ln.outstanding_principal_paise for ln in loans)

    delinq_bps = round((delinquent_loans / len(loans)) * 10_000) if loans else 0
    kill_status = "BREACHED_REVIEW" if delinq_bps > 500 else "HEALTHY"

    return PortfolioMetricsOut(
        total_merchants=total_merchants,
        total_loans=len(loans),
        active_loans=active_loans,
        paused_loans=paused_loans,
        delinquent_loans=delinquent_loans,
        total_disbursed_paise=total_disbursed,
        total_outstanding_paise=total_outstanding,
        ai_kill_switch_active=dec_repo.is_kill_switch_active(segment="global"),
        pilot_kill_metric_status=kill_status,
        delinquency_rate_bps=delinq_bps,
    )


def get_decision_detail(db: Session, *, decision_id: str) -> DecisionOut:
    """Fetch a single decision with reason codes and model version."""
    repo = OpsRepository(db)
    dec = repo.get_decision(decision_id)
    if dec is None:
        raise AppError(code="NOT_FOUND", message="Decision not found.", status_code=404)
    return DecisionOut.model_validate(dec)


def list_recent_decisions(db: Session, *, limit: int = 50) -> list[DecisionOut]:
    """List recent decisions for the ops console."""
    repo = OpsRepository(db)
    return [DecisionOut.model_validate(d) for d in repo.list_recent_decisions(limit=limit)]


def request_kill_switch(
    db: Session,
    *,
    actor: AuthenticatedActor,
    scope: str,
    enabled: bool,
) -> KillSwitchOut:
    """Create a pending kill-switch request (requires a second approver)."""
    repo = OpsRepository(db)
    ks = KillSwitch(
        id=str(uuid4()),
        scope=scope,
        enabled=enabled,
        requested_by=actor.user_id,
        approved_by=None,
    )
    repo.create_kill_switch_request(ks)
    record_audit_event(
        db,
        actor_id=actor.user_id,
        actor_role=actor.role.value,
        action="KILL_SWITCH_REQUESTED",
        entity_type="kill_switch",
        entity_id=ks.id,
        payload={"scope": scope, "enabled": enabled},
    )
    db.commit()
    return KillSwitchOut.model_validate(ks)


def approve_kill_switch(
    db: Session,
    *,
    actor: AuthenticatedActor,
    kill_switch_id: str,
) -> KillSwitchOut:
    """Approve a pending kill-switch request (four-eyes: approver != requester)."""
    repo = OpsRepository(db)
    ks = repo.get_kill_switch(kill_switch_id)
    if ks is None:
        raise AppError(code="NOT_FOUND", message="Kill-switch request not found.", status_code=404)
    if ks.requested_by == actor.user_id:
        raise AppError(
            code="FOUR_EYES_REQUIRED",
            message="A different ops/risk approver must approve this kill-switch change.",
            status_code=403,
        )
    if ks.approved_by is None:
        ks.approved_by = actor.user_id
        ks.updated_at = datetime.now(UTC)
        record_audit_event(
            db,
            actor_id=actor.user_id,
            actor_role=actor.role.value,
            action="KILL_SWITCH_APPROVED",
            entity_type="kill_switch",
            entity_id=ks.id,
            payload={"scope": ks.scope, "enabled": ks.enabled},
        )
        db.commit()
    return KillSwitchOut.model_validate(ks)


def list_kill_switches(db: Session) -> list[KillSwitchOut]:
    """List kill-switch history and current state."""
    repo = OpsRepository(db)
    return [KillSwitchOut.model_validate(k) for k in repo.list_kill_switches()]


def list_model_inventory(db: Session) -> list[ModelInventoryOut]:
    """List registered ML models and their metrics/tiers."""
    repo = OpsRepository(db)
    return [ModelInventoryOut.model_validate(m) for m in repo.list_models()]


def get_lender_portfolio(db: Session) -> LenderPortfolioOut:
    """Return read-only lender portfolio without merchant PII."""
    repo = OpsRepository(db)
    loans = repo.list_all_loans()
    summaries = [
        LenderLoanSummary(
            loan_id=ln.id,
            lender_loan_ref=ln.lender_loan_ref,
            principal_paise=ln.principal_paise,
            outstanding_principal_paise=ln.outstanding_principal_paise,
            state=ln.state,
            apr_bps=ln.apr_bps,
            extension_days_used=ln.extension_days_used,
            created_at=ln.created_at,
        )
        for ln in loans
    ]
    return LenderPortfolioOut(
        lender_id="lender-mock-nbfc-01",
        total_loans=len(summaries),
        total_principal_paise=sum(s.principal_paise for s in summaries),
        total_outstanding_paise=sum(s.outstanding_principal_paise for s in summaries),
        loans=summaries,
    )
