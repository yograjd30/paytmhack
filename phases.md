# Phases: Flex Line

Build order for the project. Complete phases in order unless a note says they can run in parallel. Each phase ends with exit criteria; do not start the next phase until they are met. Update `memory.md` after every task.

**Time:** the hackathon deadline and team size are not confirmed yet. Phases are sized by effort (S, M, L), not by days. See section 11 for how to compress if time is short.

Effort key: S = about half a day, M = about one day, L = about two days (one focused developer, rough guide).

---

## Phase 0: Foundations (S)

**Goal:** a running skeleton with security and quality tooling in place from the first commit.

Deliverables
- Repo structure from `architecture.md`; `docker-compose.yml` runs api, worker, postgres, redis, web
- `core/config.py`, `core/db.py`, `core/errors.py`, `core/logging.py` (with PII scrubber), `core/money.py`
- Health endpoint; error envelope; request IDs
- Alembic set up; first migration
- Pre-commit (ruff, mypy, gitleaks), CI workflow (lint, tests, bandit, pip-audit)
- `memory.md` created in the format from `rules.md`
- `docs/adr/001-modular-monolith.md`

Exit criteria
- [ ] `docker compose up` starts everything; health check passes
- [ ] CI is green on an empty test suite plus one smoke test
- [ ] No secrets in the repo; `.env.example` has names only

## Phase 1: Identity, tenancy and consent (M)

**Goal:** nobody can read anyone else's data, and data use is tied to consent.

Deliverables
- `identity`: users, roles, Argon2 hashing, login, refresh rotation, logout, MFA (TOTP) for ops roles
- `core/deps.py`: auth and permission dependencies; role/permission matrix in code
- Postgres RLS policies and tenant context on every session
- `consent`: purposes, scopes, grant, revoke, expiry, history; consent check helper used by data modules
- `audit`: hash-chained log with verify function
- Security tests: IDOR, RLS isolation, consent revocation, token expiry, rate limits

Exit criteria
- [ ] Authorization matrix test passes for every role and route
- [ ] A merchant cannot fetch another merchant's record (test proves it)
- [ ] Revoking consent blocks the next data read (test proves it)
- [ ] Audit chain verification detects a tampered row (test proves it)

## Phase 2: Synthetic data and the ledger (M to L)

**Goal:** realistic merchant data and a trustworthy money core.

Deliverables
- `ml/simulate`: synthetic merchants and daily settlements (weekday pattern, seasonality, festivals, shocks, noise); at least three merchant archetypes (kirana, pharmacy, small wholesale)
- `ingestion` + `paytm_settlements_mock` adapter (consent-aware)
- `ledger`: accounts, balanced transactions, append-only trigger, idempotency, reversal entries, balance queries
- Reconciliation job (ledger vs mock disbursals/settlements)
- Hypothesis property tests for ledger invariants
- `docs/adr/002-own-ledger.md`

Exit criteria
- [ ] Property tests prove: balanced entries, no mutation, idempotent replay
- [ ] Generator can produce 2,000 merchants x 12 months, all labelled synthetic
- [ ] Ingestion refuses to read without an active consent

## Phase 3: Intelligence (L)

**Goal:** detect the cash gap, decide safely, and be able to explain why.

Deliverables
- `forecasting`: seasonal baseline plus LightGBM quantile forecasts; backtest report (error by archetype)
- `gap_detector`: shortfall within window using forecast p10 and known obligations
- `decisioning`: fraud checks, policy rules, risk model, sizing, reason codes; fail-closed; stores model version and inputs hash
- Model cards and `models` table (inventory)
- Fallback standard offer path; kill switch check at the start of every decision
- `docs/adr/006-forecast-model.md`

Exit criteria
- [ ] Backtest shows forecast beats a naive baseline (report committed)
- [ ] Every decision has reason codes and a model version
- [ ] With AI disabled, the system returns the standard offer (test proves it)
- [ ] Any exception in decisioning produces no offer (test proves it)

## Phase 4: Offers, loans and flexible repayment (L)

**Goal:** the full loan lifecycle with the repayment engine that is our core differentiator.

Deliverables
- `offers`: key fact statement (APR, total cost, cost per day, schedule bounds), expiry
- `loans`: state machine with transitions in one transaction, audit and outbox event
- Cooling-off and cancel flow
- Mock lender and mock UPI disbursal adapters; disbursal posts ledger entries
- `repayment`: percent-of-settlement, daily cap, pause threshold, bounded tenor extension, fixed APR accrual
- Optional: direct-to-supplier payout flow **[VERIFY regulatory]**
- `docs/adr/003-discrete-draws.md`, `docs/adr/007-variable-schedule.md`

Exit criteria
- [ ] Invalid state transitions are rejected (test proves it)
- [ ] Repayment engine passes worked-example tests from `architecture.md` section 7
- [ ] Every money movement has balanced ledger entries and an idempotency key
- [ ] Total extension never exceeds `max_tenor_days` (property test)

## Phase 5: Collections, explainer and ops (M to L)

**Goal:** trust features and human control.

Deliverables
- `collections`: early-warning (actual vs forecast), repayment holiday offer, human callback escalation
- `explainer`: LLM gateway with Presidio scrubbing, allowlisted templates, JSON schema validation, number-matching check, template fallback; en, hi, kn
- `ops`: portfolio metrics, pilot kill-metric endpoint, decision drill-down, kill switch request and approval (four-eyes)
- Model inventory endpoints
- AI tests: prompt-injection samples, LLM-down fallback, number mismatch rejection

Exit criteria
- [ ] The explainer never receives PII (test inspects the outbound payload)
- [ ] LLM outage degrades to template text, not an error
- [ ] Kill switch needs two different approvers and takes effect on the next decision
- [ ] Early warning triggers a holiday offer before delinquency in the simulator

## Phase 6: Frontend (L) (can start in parallel after Phase 1 with mock API data)

**Goal:** the demo and the real merchant experience, following `design.md`.

Deliverables
- App shell, auth, i18n (en, hi, kn), design tokens, shared components
- Merchant: home with forecast and gap alert, offer screen with cost per day, consent prompts, loan and repayment views, holiday offer
- Privacy dashboard: purposes, revoke, export, delete
- Soundbox simulator with voice explanation
- **Slow Week split-screen** comparison
- Ops console: portfolio, kill metric, decision drill-down, kill switch flow
- Lender read-only view
- PWA install, low-end Android performance pass

Exit criteria
- [ ] Every PRD P0 feature is reachable in the UI
- [ ] Accessibility checks pass (keyboard, contrast, screen reader labels)
- [ ] No tokens in `localStorage`; strict CSP set
- [ ] Works on a 360px wide viewport

## Phase 7: Security hardening and verification (M)

**Goal:** prove the security and privacy claims instead of just stating them.

Deliverables
- `docs/threat-model.md` (STRIDE per component, mitigation, test link)
- `docs/compliance-matrix.md` (RBI digital lending, RBI AI guidance, DPDP, OWASP API Top 10), each item marked IMPLEMENTED IN DEMO or DOCUMENTED ONLY
- Full security test suite run; fix findings
- Dependency, secret and SAST scans clean; SBOM generated
- Erase and export flows tested end to end
- Breach runbook (72-hour notification steps)

Exit criteria
- [ ] All P0 threats have a mitigation and a passing test
- [ ] CI security jobs are green
- [ ] Compliance matrix is honest: nothing marked implemented that is not

## Phase 8: Pilot simulator, demo and pitch (M)

**Goal:** show the proof and tell the story.

Deliverables
- Pilot simulator: randomised control (standard installments) vs Flex Line over simulated weeks; primary metrics and the kill metric on the ops console
- Demo script (5 minutes, from `prd.md` section 8), seeded demo data, one-command reset
- Pitch deck in the case-study order: Customer, Market, Why Paytm, Regulatory, Business case, Key risks, Pilot, Product and AI core, Live demo
- Business case with explicit assumptions (no invented Paytm numbers)
- "Remove the AI" demo: flip the kill switch, show the fallback
- Rehearsed Q&A: security, privacy, regulation, limits of synthetic data

Exit criteria
- [ ] Full demo runs end to end twice without manual fixes
- [ ] Backup recording of the demo exists
- [ ] Every claim in the deck traces to a source or a labelled assumption

---

## 9. Critical demo path (must never break)

Synthetic data, then forecast and gap alert, then offer with cost per day, then consent, then draw and ledger, then Slow Week comparison, then early warning holiday, then ops kill metric and kill switch fallback, then consent revoke and audit trail.

## 10. Dependencies

```mermaid
flowchart LR
  P0[Phase 0] --> P1[Phase 1]
  P1 --> P2[Phase 2]
  P2 --> P3[Phase 3]
  P3 --> P4[Phase 4]
  P4 --> P5[Phase 5]
  P1 -.mock API.-> P6[Phase 6]
  P5 --> P6
  P5 --> P7[Phase 7]
  P6 --> P8[Phase 8]
  P7 --> P8
```

## 11. If time is short (cut lines)

Cut in this order, and say what was cut in the pitch:

1. Direct-to-supplier payout, lender view, model inventory UI (P2)
2. Hindi and Kannada voice (keep text in all three languages)
3. Fraud checks beyond basic velocity
4. Human callback flow (keep the holiday offer)
5. LightGBM (keep the seasonal baseline)

**Never cut:** consent and RLS, the ledger with its tests, the repayment engine, the kill switch and fallback, the audit log, the Slow Week demo, PII scrubbing before the LLM.

## 12. Task tracking

Break each phase into tickets (`TKT-###`) with: title, story, priority, area (BE, FE, ML, SEC), acceptance criteria (Given/When/Then), and security/privacy acceptance. Keep the current ticket in `memory.md`.
