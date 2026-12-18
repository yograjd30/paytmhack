# ADR-001: Modular Monolith over Microservices

- **Status:** Accepted
- **Date:** 2026-12-18

## Context
Flex Line is being built for the Paytm Build for India AI Hackathon. The system includes identity & consent, settlement ingestion, forecasting & gap detection, credit decisioning, offers & loans, a double-entry ledger, flexible repayment, collections early warning, an explain-only LLM gateway, ops/kill-switch, and a hash-chained audit log.

## Decision
We will build Flex Line as a **modular monolith** using a single FastAPI application (`backend/app/main.py`) plus a background worker (`arq`), backed by PostgreSQL 16 (with Row-Level Security) and Redis.

Module boundaries are strictly enforced by convention:
- Each domain lives under `backend/app/modules/<module>/` with `router.py`, `service.py`, `repository.py`, `schemas.py`, `models.py`, and `events.py`.
- Modules communicate only through `service.py` interfaces, never by importing another module's `repository.py` or ORM models directly.

## Consequences
- **Positive:** Single deployment unit, one `docker compose up` command for the demo, ACID transactions across loan state transitions, ledger entries, audit log, and outbox events, and low operational overhead.
- **Negative:** Requires discipline to preserve module boundaries so components can be extracted into separate services later if needed.
