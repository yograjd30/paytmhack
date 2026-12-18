# Project memory

## Current focus
- Phase: Phases 0–8 Complete
- Task: Ready for live Docker Compose verification and hackathon demo rehearsal
- File(s) being worked on: memory.md
- Status: done

## Completed
- [2026-12-18] Phase 7 & 8 complete: `docs/threat-model.md` (STRIDE + 72-hour DPDP breach runbook), `docs/compliance-matrix.md` (RBI Digital Lending, RBI AI/MRM, DPDP, OWASP API Top 10), `backend/scripts/seed.py` (verified synthetic seeder), `docs/demo-script.md` (5-minute demo walkthrough), and full verification (`ruff`, `mypy --strict`, `bandit`, `23/23` pytest, `tsc --noEmit`, `vite build` all green).
- [2026-12-18] Phase 6 complete: React 18 + TypeScript + Tailwind + i18n (`en`/`hi`/`kn`) + Recharts frontend (`MerchantHomeView`, `SoundboxView`, `SlowWeekView`, `PrivacyView`, `OpsConsoleView`, `LenderView`).
- [2026-12-18] Phase 5 complete: `collections/`, `explainer/`, `ops/`, `demo/`, `docs/adr/005-llm-explainer-boundary.md`, Alembic `0006`.
- [2026-12-18] Phase 4 complete: `offers/`, `loans/`, `repayment/`, mock lender/UPI adapters, ADR-003 & ADR-007, Alembic `0005`.
- [2026-12-18] Phase 3 complete: forecasting (`seasonal-quantile-v1`), backtest report, gap detector, fail-closed decisioning + fallback, model inventory, Alembic `0004`.
- [2026-12-18] Phase 2 complete: synthetic generator (2,000 × 12m), consent-aware ingestion, double-entry ledger + Hypothesis property tests + reconciliation, Alembic `0003`.
- [2026-12-18] Phase 1 complete: identity, RBAC/IDOR, Postgres RLS, consent/privacy, hash-chained audit log, Alembic `0002`.
- [2026-12-18] Phase 0 complete: repo skeleton, core modules, Alembic baseline, Docker Compose, CI, ADR-001.

## In progress / next up
- Start Docker Desktop and run `docker compose up --build` to verify live PostgreSQL 16 + Redis + API + Worker + Web containers.

## Decisions made (link to ADRs)
- Modular monolith (FastAPI + worker + Postgres 16 + Redis) over microservices (`docs/adr/001-modular-monolith.md`)
- Custom double-entry ledger inside modular monolith (`docs/adr/002-own-ledger.md`)
- Discrete micro-draws vs revolving line (`docs/adr/003-discrete-draws.md`)
- Explain-only LLM gateway and deterministic fallback (`docs/adr/005-llm-explainer-boundary.md`)
- Seasonal quantile forecasting model (`docs/adr/006-forecast-model.md`)
- Variable repayment schedule with fixed APR (`docs/adr/007-variable-schedule.md`)

## Open questions / blockers
- Docker Desktop daemon was not running during build; `docker compose up` remains to be run with Docker Desktop started.
- Items marked `[VERIFY]` in `prd.md` and `docs/compliance-matrix.md` remain open for pitch fact-checking.

## Known gaps and [VERIFY] items
- All external integrations (Paytm settlements, lender, UPI disbursal, KYC) are mocked.
- Synthetic data only.
