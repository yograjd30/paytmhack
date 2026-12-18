# Architecture: Flex Line

Read `prd.md` first. Rules for building are in `rules.md`; build order is in `phases.md`; visuals in `design.md`.

---

## 1. Architecture at a glance

**Style:** modular monolith (one FastAPI app + one background worker + Postgres + Redis) with strict module boundaries. We choose this over microservices because a hackathon team cannot operate many services, but the module boundaries keep each part replaceable and make the design easy to explain to judges.

```mermaid
flowchart LR
  subgraph Clients
    M[Merchant PWA + Soundbox simulator]
    O[Ops / Risk console]
    L[Lender read-only view]
  end
  subgraph API[FastAPI modular monolith]
    AUTH[identity + consent]
    ING[ingestion]
    FC[forecasting + gap detector]
    DEC[decisioning]
    OFF[offers + loans]
    LED[ledger]
    REP[repayment engine]
    COL[collections early warning]
    EXP[explainer gateway]
    OPS[ops + kill switch]
    AUD[audit]
  end
  W[Background worker]
  PG[(PostgreSQL 16 + RLS)]
  R[(Redis)]
  LLM[LLM provider]
  MOCK[Mock adapters: Paytm settlements, lender, UPI disbursal, KYC]
  M --> API
  O --> API
  L --> API
  API --> PG
  API --> R
  W --> PG
  W --> R
  ING --> MOCK
  OFF --> MOCK
  EXP -->|scrubbed text only| LLM
```

## 2. App flow

### 2.1 End-to-end flow (happy path)

```mermaid
sequenceDiagram
  participant Sim as Settlement simulator (mock Paytm)
  participant ING as Ingestion
  participant FC as Forecast + Gap detector
  participant DEC as Decision engine
  participant OFF as Offer service
  participant M as Merchant
  participant LN as Loan + Ledger
  participant REP as Repayment engine
  participant COL as Early warning
  Sim->>ING: daily settlements (consented scope only)
  ING->>FC: cleaned time series
  FC->>DEC: forecast + gap event
  DEC->>OFF: decision + reason codes + sized amount
  OFF->>M: offer + key fact statement + voice explainer
  M->>OFF: accept (consent scopes shown)
  OFF->>LN: create draw, start cooling-off
  LN->>LN: disburse (mock), post ledger entries
  loop each day
    Sim->>REP: settlement amount
    REP->>LN: repayment entry (percent of settlement, capped, or paused)
    REP->>COL: actual vs forecast
  end
  COL->>M: repayment holiday offer if tracking below forecast
```

### 2.2 Decision flow (fail-closed)

1. Check kill switch. If AI decisioning is disabled, use the fallback standard offer.
2. Check consent. Missing or revoked consent means no data read and no offer.
3. Run fraud checks, then policy rules (hard limits), then the risk model.
4. Size the draw to the forecast gap, capped by the policy limit.
5. Store the decision with model version, inputs hash, reason codes.
6. Any exception means no offer (never a default approve).

### 2.3 Loan state machine

`OFFERED -> ACCEPTED -> COOLING_OFF -> DISBURSED -> REPAYING <-> PAUSED -> CLOSED`
Side exits: `OFFERED -> EXPIRED`, `COOLING_OFF -> CANCELLED`, `REPAYING -> DELINQUENT -> DEFAULTED`.
Every transition: one DB transaction, one audit entry, one outbox event.

## 3. Tech stack

| Layer | Choice | Why |
|---|---|---|
| Language (backend) | Python 3.12 | Fast to build; ML and API in one language |
| API framework | FastAPI + Pydantic v2 | Typed contracts, auto OpenAPI |
| ORM / migrations | SQLAlchemy 2.x + Alembic | Mature, explicit |
| Database | PostgreSQL 16 | Transactions, row-level security, JSONB |
| Cache / queue | Redis + arq | Light async job queue, rate limits |
| Auth | PyJWT + Argon2 (argon2-cffi), TOTP for ops (pyotp) | Short-lived access tokens, rotating refresh cookie |
| Authorization | RBAC + ownership checks in one policy module, plus Postgres RLS | Defence in depth |
| ML / forecasting | pandas, scikit-learn, LightGBM, statsmodels (seasonal baseline) | Explainable, small-data friendly |
| PII scrubbing | Microsoft Presidio (analyzer + anonymizer) | Gate before any text reaches the LLM and logs |
| LLM | Provider-agnostic client behind `explainer` gateway (default: Gemini API or Claude API) | Swappable; explain-only |
| Frontend | React 18 + TypeScript + Vite | Fast PWA build |
| UI | Tailwind CSS + shadcn/ui primitives | Consistent, accessible components |
| Data fetching | TanStack Query | Caching, retries |
| i18n | i18next (en, hi, kn) | Merchant languages |
| Charts | Recharts | Forecast bands, split-screen comparison |
| Voice (demo) | Web Speech API (TTS) for demo; optional Indic TTS service **[VERIFY availability]** | No cost, offline-friendly |
| PWA | vite-plugin-pwa | Installable on low-end Android |
| Testing | pytest, Hypothesis, pytest-asyncio; Vitest, Playwright | Property tests for ledger |
| Quality | ruff, mypy, eslint, prettier, pre-commit | Consistent code |
| Security tooling | bandit, pip-audit, gitleaks, npm audit, CycloneDX SBOM | Secure SDLC |
| Observability | OpenTelemetry + structured JSON logs | Traceable decisions |
| Runtime | Docker Compose (api, worker, postgres, redis, web) | One-command demo |
| CI | GitHub Actions | Lint, test, scan on every push |

Optional (only if time allows): Keycloak for identity, OPA or Casbin for policy, HashiCorp Vault for secrets. Record the choice in an ADR.

## 4. Folder and file structure

```
flex-line/
├── README.md
├── prd.md
├── architecture.md
├── rules.md
├── phases.md
├── design.md
├── memory.md                      # created in Phase 0 (progress tracker)
├── docker-compose.yml
├── .env.example                   # variable names only, never real values
├── .pre-commit-config.yaml
├── .github/workflows/ci.yml
├── backend/
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── alembic/versions/
│   ├── app/
│   │   ├── main.py                # app factory, middleware, router mounting
│   │   ├── core/
│   │   │   ├── config.py          # typed settings from env
│   │   │   ├── db.py              # engine, session, RLS context setter
│   │   │   ├── security.py        # hashing, JWT, field encryption helpers
│   │   │   ├── deps.py            # auth + permission dependencies
│   │   │   ├── errors.py          # error taxonomy + handlers
│   │   │   ├── logging.py         # structured logs + PII scrubber
│   │   │   ├── money.py           # Paise type, rounding rules
│   │   │   └── idempotency.py
│   │   ├── modules/
│   │   │   ├── identity/          # users, roles, sessions, MFA
│   │   │   ├── consent/           # consent ledger, purposes, revocation
│   │   │   ├── merchants/
│   │   │   ├── ingestion/         # settlement ingest via adapters
│   │   │   ├── forecasting/       # features, models, backtests
│   │   │   ├── gap_detector/
│   │   │   ├── decisioning/       # policy rules, risk model, reason codes
│   │   │   ├── offers/            # offers, key fact statement
│   │   │   ├── loans/             # draw state machine
│   │   │   ├── ledger/            # accounts, entries, invariants, reconcile
│   │   │   ├── repayment/         # flexible schedule engine
│   │   │   ├── collections/       # early warning, holidays, callbacks
│   │   │   ├── explainer/         # LLM gateway, templates, scrubbing
│   │   │   ├── notifications/
│   │   │   ├── ops/               # metrics, kill switch, four-eyes approvals
│   │   │   └── audit/             # hash-chained log
│   │   ├── adapters/              # ALL external systems live here, all mocked
│   │   │   ├── paytm_settlements_mock.py
│   │   │   ├── lender_mock.py
│   │   │   ├── upi_disbursal_mock.py
│   │   │   └── kyc_mock.py
│   │   └── workers/
│   │       ├── jobs.py            # daily settlement run, forecast refresh, reconcile
│   │       └── outbox.py          # outbox publisher
│   ├── ml/
│   │   ├── simulate/              # synthetic data generator, scenarios
│   │   ├── train/
│   │   ├── models/                # versioned artefacts + model cards
│   │   └── evaluate/              # backtests, calibration, drift checks
│   ├── scripts/                   # seed.py, run_pilot_sim.py
│   └── tests/
│       ├── unit/
│       ├── property/              # ledger invariants (Hypothesis)
│       ├── integration/
│       ├── security/              # IDOR, RLS, consent revocation, replay
│       └── simulation/            # pilot simulator checks
├── frontend/
│   ├── package.json
│   ├── vite.config.ts
│   ├── tailwind.config.ts
│   └── src/
│       ├── main.tsx
│       ├── app/                   # routes, providers, layouts
│       ├── features/
│       │   ├── merchant/          # home, offer, draw, repayments
│       │   ├── consent/           # privacy dashboard
│       │   ├── soundbox/          # voice simulator
│       │   ├── slow-week/         # split-screen demo
│       │   ├── ops/               # console, kill switch
│       │   └── lender/
│       ├── components/            # shared UI
│       ├── lib/                   # api client, money format, auth
│       ├── i18n/                  # en.json, hi.json, kn.json
│       └── styles/                # tokens.css, globals.css
└── docs/
    ├── adr/                       # one file per decision
    ├── threat-model.md
    └── compliance-matrix.md
```

**Module convention (every folder in `modules/`):** `router.py` (HTTP only), `service.py` (business logic), `repository.py` (DB access), `schemas.py` (Pydantic), `models.py` (SQLAlchemy), `events.py`, `tests` mirrored under `backend/tests`. Modules call each other through `service.py` interfaces only, never through another module's repository.

## 5. Data model (key tables)

| Table | Key columns | Notes |
|---|---|---|
| `users` | id, role, email_hash, password_hash, mfa_secret_enc | Roles: merchant, ops, risk, lender, auditor, admin |
| `merchants` | id, user_id, name_enc, segment, language, tenant_key | PII fields encrypted |
| `consents` | id, merchant_id, purpose, scope, granted_at, expires_at, revoked_at | Append-only; revocation is a new row or flag with history |
| `settlements` | id, merchant_id, date, amount_paise, source | Synthetic only |
| `forecasts` | id, merchant_id, generated_at, horizon, p10/p50/p90 JSONB, model_version | |
| `gap_events` | id, merchant_id, forecast_id, shortfall_paise, window_start, window_end | |
| `decisions` | id, merchant_id, gap_event_id, outcome, amount_paise, reason_codes, model_version, inputs_hash, ai_mode | |
| `offers` | id, decision_id, kfs JSONB, apr_bps, expires_at, status | |
| `loans` | id, merchant_id, offer_id, principal_paise, state, repay_pct, daily_cap_paise, max_tenor_days | |
| `ledger_accounts` | id, owner_type, owner_id, kind | merchant, lender, fee, suspense |
| `ledger_entries` | id, txn_id, account_id, direction, amount_paise, created_at | **Immutable** (no UPDATE/DELETE, enforced by trigger) |
| `repayments` | id, loan_id, date, settlement_paise, due_paise, collected_paise, status | |
| `repayment_holidays` | id, loan_id, start, end, reason | |
| `audit_log` | id, actor, action, entity, payload_hash, prev_hash, hash | Hash chain |
| `outbox` | id, topic, payload, published_at | Transactional outbox |
| `kill_switch` | id, scope, enabled, requested_by, approved_by | Four-eyes |
| `models` | id, name, version, tier, metrics JSONB, approved_by | Model inventory |

**Ledger invariants:** (1) per transaction, debits equal credits; (2) entries never change; (3) no negative balance except lender-funding accounts; (4) every entry belongs to a business event with an idempotency key.

## 6. API outline (v1)

All under `/api/v1`. All writes require an `Idempotency-Key` header. Errors use one envelope (see `rules.md`).

| Area | Endpoints |
|---|---|
| Auth | `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `POST /auth/mfa/verify` |
| Consent | `GET /consents`, `POST /consents`, `POST /consents/{id}/revoke`, `GET /privacy/export`, `POST /privacy/erase` |
| Merchant | `GET /merchants/me`, `GET /merchants/me/settlements`, `GET /merchants/me/forecast` |
| Offers | `GET /offers`, `POST /offers/{id}/accept`, `POST /offers/{id}/decline` |
| Loans | `GET /loans`, `GET /loans/{id}`, `POST /loans/{id}/cancel` (cooling-off) |
| Repayments | `GET /loans/{id}/repayments`, `POST /loans/{id}/holiday/accept` |
| Explainer | `POST /explain/offer/{id}` (language param) |
| Ops | `GET /ops/portfolio`, `GET /ops/decisions/{id}`, `POST /ops/kill-switch/request`, `POST /ops/kill-switch/{id}/approve` |
| Demo | `POST /demo/slow-week/run`, `POST /demo/pilot/run` (non-production, flagged) |

## 7. Repayment engine rules

For each settlement day, for each loan in `REPAYING`:
1. `due = min(repay_pct * settlement, daily_cap, outstanding)`.
2. If `settlement < pause_threshold`, set `due = 0` (PAUSED) and add the day to the tenor extension counter.
3. Total extension is bounded by `max_tenor_days`. Beyond the bound, escalate to the human callback.
4. APR is fixed at offer time; interest accrues daily on outstanding principal. Only the **schedule** floats.
5. Every result posts to the ledger in one transaction.

Worked example (illustrative, synthetic): settlement 4,000, repay_pct 10%, daily_cap 600 gives due 400. Settlement 900 with pause_threshold 1,200 gives due 0 and one extension day. Standard installments of 600 would take 67% of that slow day.

## 8. AI and ML design

| Component | Approach | Rule |
|---|---|---|
| Forecast | Seasonal baseline (statsmodels) plus LightGBM on calendar and lag features; quantile outputs (p10, p50, p90) | Backtest before use; report error |
| Gap detector | Shortfall when forecast p10 cash after known obligations falls below zero within the window | Deterministic given the forecast |
| Risk model | Gradient boosting or logistic regression on aggregate behavioural features (no PII) | Calibrated; model card; reason codes via SHAP or coefficient attribution |
| Decision engine | Hard policy rules first, then risk model, then sizing | Fail-closed |
| Early warning | Actual vs forecast ratio over rolling days triggers holiday offer | Thresholds in config |
| Explainer | LLM turns reason codes into plain language in the chosen language | No PII in, structured output validated, cannot change decisions |
| Fallback | Standard flat daily-installment offer | Used when kill switch on, model fails, or confidence low |

The "remove the AI" test: with AI off, the system must still run end to end on the fallback, and the Slow Week demo must visibly worsen.

## 9. Security architecture summary

Full rules are in `rules.md`. Core points:
- Tenant isolation through Postgres RLS; every request sets the tenant context.
- Field-level envelope encryption for PII; keys from environment or a secrets manager, never in code.
- LLM egress only through `explainer` gateway: scrub with Presidio, allowlisted templates, schema-validated output.
- Hash-chained audit log; four-eyes for kill switch and limit changes.
- Consent checked at read time in `ingestion` and `forecasting`, not only at signup.

## 10. Environments

| Env | How |
|---|---|
| Local | `docker compose up` (api, worker, postgres, redis, web) |
| CI | GitHub Actions: lint, type check, tests, security scans, SBOM |
| Demo | Same compose file on a laptop; optional free-tier hosting with synthetic data only |

## 11. ADRs to write (one file each in `docs/adr/`)

1. Modular monolith over microservices
2. Own double-entry ledger (inspired by Formance/Blnk) vs adopting one
3. Discrete micro-draws vs revolving line
4. Auth approach (custom JWT vs Keycloak)
5. LLM provider and explain-only boundary
6. Forecast model choice
7. Variable schedule with fixed APR
