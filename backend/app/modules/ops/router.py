"""Ops console and lender read-only HTTP routers."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import AuthenticatedActor, Permission, require_permission
from app.core.idempotency import require_idempotency_key
from app.modules.decisioning.schemas import DecisionOut, ModelInventoryOut
from app.modules.ops.schemas import (
    KillSwitchOut,
    KillSwitchRequestIn,
    LenderPortfolioOut,
    PortfolioMetricsOut,
)
from app.modules.ops.service import (
    approve_kill_switch,
    get_decision_detail,
    get_lender_portfolio,
    get_portfolio_metrics,
    list_kill_switches,
    list_model_inventory,
    list_recent_decisions,
    request_kill_switch,
)

router = APIRouter(prefix="/api/v1/ops", tags=["ops"])
lender_router = APIRouter(prefix="/api/v1/lender", tags=["lender"])


@router.get("/portfolio", response_model=PortfolioMetricsOut)
def ops_portfolio(
    _actor: AuthenticatedActor = Depends(require_permission(Permission.OPS_PORTFOLIO_READ)),
    db: Session = Depends(get_db),
) -> PortfolioMetricsOut:
    """Return portfolio metrics and pilot kill-metric status."""
    return get_portfolio_metrics(db)


@router.get("/decisions", response_model=list[DecisionOut])
def ops_decisions(
    limit: int = Query(default=50, ge=1, le=200),
    _actor: AuthenticatedActor = Depends(require_permission(Permission.OPS_DECISION_READ)),
    db: Session = Depends(get_db),
) -> list[DecisionOut]:
    """List recent credit decisions with reason codes."""
    return list_recent_decisions(db, limit=limit)


@router.get("/decisions/{decision_id}", response_model=DecisionOut)
def ops_decision_detail(
    decision_id: str,
    _actor: AuthenticatedActor = Depends(require_permission(Permission.OPS_DECISION_READ)),
    db: Session = Depends(get_db),
) -> DecisionOut:
    """Drill down into a single credit decision."""
    return get_decision_detail(db, decision_id=decision_id)


@router.get("/kill-switch", response_model=list[KillSwitchOut])
def ops_list_kill_switches(
    _actor: AuthenticatedActor = Depends(require_permission(Permission.OPS_PORTFOLIO_READ)),
    db: Session = Depends(get_db),
) -> list[KillSwitchOut]:
    """List kill-switch requests and active states."""
    return list_kill_switches(db)


@router.post("/kill-switch/request", response_model=KillSwitchOut, status_code=201)
def ops_request_kill_switch(
    body: KillSwitchRequestIn,
    _idempotency_key: str = Depends(require_idempotency_key),
    actor: AuthenticatedActor = Depends(require_permission(Permission.OPS_KILL_SWITCH_REQUEST)),
    db: Session = Depends(get_db),
) -> KillSwitchOut:
    """Request a global or per-segment AI kill-switch change."""
    return request_kill_switch(db, actor=actor, scope=body.scope, enabled=body.enabled)


@router.post("/kill-switch/{kill_switch_id}/approve", response_model=KillSwitchOut)
def ops_approve_kill_switch(
    kill_switch_id: str,
    _idempotency_key: str = Depends(require_idempotency_key),
    actor: AuthenticatedActor = Depends(require_permission(Permission.OPS_KILL_SWITCH_APPROVE)),
    db: Session = Depends(get_db),
) -> KillSwitchOut:
    """Approve a pending kill-switch change (must be a different user than requester)."""
    return approve_kill_switch(db, actor=actor, kill_switch_id=kill_switch_id)


@router.get("/models", response_model=list[ModelInventoryOut])
def ops_models(
    _actor: AuthenticatedActor = Depends(require_permission(Permission.OPS_DECISION_READ)),
    db: Session = Depends(get_db),
) -> list[ModelInventoryOut]:
    """List registered ML models and their metrics/tiers."""
    return list_model_inventory(db)


@lender_router.get("/portfolio", response_model=LenderPortfolioOut)
def lender_portfolio(
    _actor: AuthenticatedActor = Depends(require_permission(Permission.LENDER_PORTFOLIO_READ)),
    db: Session = Depends(get_db),
) -> LenderPortfolioOut:
    """Read-only portfolio view for the regulated lender partner."""
    return get_lender_portfolio(db)
