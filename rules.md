# Rules: Flex Line

These rules bind every AI agent and every human contributor. Read this file, `prd.md`, `architecture.md` and `memory.md` before starting any task. If a rule blocks you, stop and ask; do not work around it.

---

## 0. Golden rules

1. **Backend correctness, security and privacy come first.** A feature that weakens any of them is not done.
2. **Fail closed.** On any error in a credit decision, consent check or permission check, the answer is "no", never "yes by default".
3. **All data is synthetic.** Never use real personal data, real credentials, real API keys or real Paytm data. Label every mock as a mock.
4. **Never invent facts.** No made-up statistics, regulations or Paytm internals. Mark unverified items `[VERIFY]` and add them to the doc's open questions.
5. **Small, reviewable steps.** One task, one focused change, tests included. Do not refactor unrelated code.
6. **Ask before big moves:** new dependency, schema change to a shipped table, change to anything in sections 5 to 7 of this file.

## 1. What to use

| Need | Use | Notes |
|---|---|---|
| Backend | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic | Async where it helps, sync where it is simpler |
| DB | PostgreSQL 16 with row-level security | Money as integer paise (`BIGINT`) |
| Queue / cache | Redis + arq | Rate limits, jobs |
| Passwords | `argon2-cffi` | Never bcrypt-with-low-cost, never plain SHA |
| Tokens | `PyJWT` | Access token 10 to 15 min, rotating refresh token in httpOnly Secure SameSite cookie |
| MFA (ops roles) | `pyotp` | Required for ops, risk, admin |
| Encryption | `cryptography` (AES-256-GCM, envelope keys) | Field-level for PII |
| PII scrubbing | `presidio-analyzer`, `presidio-anonymizer` | Before LLM and before logs |
| ML | `pandas`, `scikit-learn`, `lightgbm`, `statsmodels`, `shap` | Small, explainable models |
| Validation | Pydantic for all input and output | `extra="forbid"` on request models |
| HTTP client | `httpx` with timeouts | Always set timeouts |
| Logging | `structlog` JSON logs | With PII scrubber processor |
| Tests | `pytest`, `hypothesis`, `pytest-asyncio`, `httpx` test client | Frontend: Vitest, Playwright |
| Quality | `ruff`, `mypy --strict` on `core/` and `modules/`, `eslint`, `prettier` | Run via pre-commit |
| Security scans | `bandit`, `pip-audit`, `gitleaks`, `npm audit` | Run in CI |
| Frontend | React 18, TypeScript (strict), Vite, Tailwind, shadcn/ui, TanStack Query, i18next, Recharts | |

## 2. What to avoid

| Avoid | Instead |
|---|---|
| Floats for money | Integer paise via `core/money.py`; round only at defined points |
| `SELECT *`, raw string-built SQL | SQLAlchemy expressions or parameterised queries |
| Storing tokens in `localStorage` | httpOnly cookies |
| `eval`, `exec`, `pickle.loads` on untrusted data, `yaml.load` unsafe | Safe loaders, JSON |
| Logging request bodies, tokens, PII | Log IDs and hashes only |
| Hardcoded secrets, committed `.env` | `.env.example` with names only |
| Unmaintained or unlicensed packages | Check last release, licence, open advisories before adding |
| Large unvetted dependencies for small jobs | Write the 20 lines yourself |
| LLM calls scattered around the code | Only through `modules/explainer` gateway |
| Cross-module repository access | Call the other module's `service.py` |
| Catch-all `except Exception: pass` | Catch specific errors, log, re-raise or map to an error code |
| Mutating ledger rows | Append a reversing entry |
| Disabling security checks to make a test pass | Fix the cause |
| "Temporary" mock data that looks real (real names, real phone numbers) | Obvious synthetic values |
| Claiming compliance we have not implemented | Say "designed to align with, [VERIFY]" |
| Dependencies with copyleft licences copied into our code | Use as a library only if the licence allows; record in an ADR |

Dependency rule: before adding any package, record name, version, licence, reason in `docs/adr/` or the PR description. Pin exact versions.

## 3. Money and ledger rules

- All amounts are `int` paise. Format to rupees only in the presentation layer, with Indian digit grouping (1,00,000).
- Ledger entries are append-only (database trigger blocks UPDATE and DELETE).
- Every business event posts balanced entries in one transaction (debits equal credits).
- Every write that moves money requires an `Idempotency-Key`. Replays return the original result.
- APR is fixed at offer time. Only the repayment schedule may float.

## 4. Error handling

### 4.1 One error envelope

```
{
  "error": {
    "code": "CONSENT_REQUIRED",
    "message": "Human-readable, safe to show to the user",
    "request_id": "uuid",
    "details": { }      // optional, never contains PII or internals
  }
}
```

### 4.2 Error taxonomy

| Class | HTTP | Examples |
|---|---|---|
| Validation | 422 | `VALIDATION_FAILED` |
| Authentication | 401 | `AUTH_REQUIRED`, `TOKEN_EXPIRED` |
| Authorization | 403 | `FORBIDDEN`, `TENANT_MISMATCH` |
| Not found | 404 | Also used when a resource exists but belongs to someone else (avoid leaking existence) |
| Conflict | 409 | `IDEMPOTENCY_CONFLICT`, `INVALID_STATE_TRANSITION` |
| Policy | 403/422 | `CONSENT_REQUIRED`, `COOLING_OFF_ACTIVE`, `AI_DISABLED` |
| Rate limit | 429 | `RATE_LIMITED` |
| Upstream | 502/503 | `ADAPTER_UNAVAILABLE`, `LLM_UNAVAILABLE` |
| Internal | 500 | `INTERNAL_ERROR` (generic message only) |

### 4.3 Rules

- Never return stack traces, SQL, file paths or internal IDs of other tenants.
- Every request gets a `request_id`, which is logged and returned.
- **Fail closed** for decisions, consent and permissions. **Fail open only** for non-critical UX (for example, if the explainer is down, show the template text instead).
- Retries: only for idempotent upstream calls, with exponential backoff and a cap. Never retry a money-moving call without an idempotency key.
- Timeouts on every outbound call. Circuit breaker around the LLM and each adapter.
- Background jobs: idempotent, with a dead-letter list and an alert in the ops console.
- Partial failure in a transaction means roll back everything; the outbox ensures events are published once the transaction commits.
- If the model or LLM fails, the system falls back to the standard offer or template text and writes an audit entry saying so.

## 5. AI boundaries

### 5.1 What AI may do
- Forecast settlements, flag likely cash gaps, score risk (as an input to policy rules).
- Turn reason codes into plain-language explanations in en, hi, kn.
- Summarise ops metrics for humans (no actions).

### 5.2 What AI must never do
- **Approve, size or change a loan by itself.** Decisions come from the decision engine (policy rules + model + sizing), not from an LLM.
- Receive PII. Names, phone numbers, account numbers and exact addresses are removed or replaced with tokens before any text reaches an LLM.
- Call tools or APIs that write data. The explainer has no tool access.
- Override the kill switch, consent state or a human decision.
- Train or fine-tune on user data. Models train on synthetic data only in this project.
- Invent numbers. The explainer may only use values passed in its input (amount, cost per day, dates).
- Present itself as a human, or hide that an explanation is AI-generated.

### 5.3 Controls
| Control | Rule |
|---|---|
| Explain-only gateway | `modules/explainer` is the only code that talks to an LLM |
| Prompt templates | Allowlisted, versioned; user text is data, never instructions |
| Untrusted inputs | Merchant free text (supplier names, UPI remarks) is treated as hostile: scrubbed, length-limited, never placed in a system prompt |
| Output validation | LLM output must match a JSON schema; numbers in the output must equal numbers in the input; otherwise use template text |
| Model governance | Every model has a card (purpose, data, metrics, limits), a version, a tier, an approver; decisions store the model version |
| Human oversight | Ops can override a decision; non-AI channel and grievance path offered to merchants |
| Kill switch | Global and per-segment; four-eyes approval; falls back to the standard offer; takes effect on the next decision |
| Monitoring | Track forecast error, drift and delinquency by cohort; alert thresholds in config |
| Logging | Log prompt template ID, model version, input hash and validation result, not raw PII |
| Uncertainty | Low-confidence forecasts lead to the standard offer or no offer, never a bigger offer |

## 6. Security rules

- Every route has an explicit auth and permission dependency. No route is public except health and login.
- Every query for tenant data runs under the tenant context so RLS applies. Write a test for each new table.
- Check ownership on object access (IDOR): `GET /loans/{id}` must verify the loan belongs to the caller.
- Webhook-style inputs (mock adapters) are signed and checked with a timestamp (replay protection).
- Input limits: body size, string length, list size; rate limits per user and per IP.
- Secrets come from environment or a secrets manager. Rotate-ready. Never print them.
- Roles follow least privilege (merchant, ops, risk, lender read-only, auditor, admin, service). Ops and admin require MFA. Kill switch and limit changes need two different approvers.
- Audit log entries for: logins, consent changes, decisions, offers, kill switch, config and role changes, data export and erase.
- Dependency, secret and SAST scans must pass in CI before merge.

## 7. Privacy rules

- **Purpose limitation:** each consent has a purpose and scope. Code reads only fields allowed by an active consent. Revocation takes effect immediately for new reads.
- **Minimisation:** collect only what a feature needs. Never request contacts, SMS, location or device data.
- **Storage:** PII fields encrypted at rest; derived ML features are pseudonymised.
- **Retention and erasure:** retention schedule in config; erase and export endpoints work end to end and are tested.
- **Logs:** no PII. A log scrubber runs on every log line.
- **Transparency:** merchants can see what data is used, why, and what changed their offer.
- **Design to** RBI Digital Lending Directions 2025, RBI AI and model-risk guidance (Dec 2026) and DPDP Rules 2025. Phrase this as "designed to align with, [VERIFY]", not "compliant".

## 8. Code style and structure

- Follow the module convention in `architecture.md` (`router`, `service`, `repository`, `schemas`, `models`, `events`).
- Routers contain no business logic. Services contain no HTTP. Repositories contain no business rules.
- Type hints everywhere. Docstrings on public service functions (what, inputs, errors).
- Functions short and named for what they do. No dead code, no commented-out blocks.
- Conventional commits (`feat:`, `fix:`, `test:`, `docs:`, `chore:`).
- Frontend: TypeScript strict, no `any`, API types generated from OpenAPI, all strings through i18n, design tokens from `design.md` only.

## 9. Testing rules

- Every feature ships with tests. Backend feature without tests is not done.
- **Ledger:** Hypothesis property tests (balanced entries, no mutation, idempotent replay).
- **Security tests:** authorization matrix and IDOR, RLS isolation, consent revocation, replay, rate limits, error-envelope leaks.
- **AI tests:** explainer output schema and number-matching, prompt-injection samples, fallback when LLM or model fails, kill switch effect.
- **Simulation tests:** repayment engine against synthetic slow weeks; pilot simulator sanity.
- Do not weaken or delete a failing test without explaining why.

## 10. Agent working protocol (for Antigravity and any AI agent)

1. **Start of every session:** read `rules.md`, `prd.md`, `architecture.md`, `phases.md` and `memory.md` in that order.
2. Work only on the current phase and task in `memory.md`. If asked for something outside it, say so and confirm.
3. **Plan first:** state the files you will create or change and the tests you will add. Wait for approval on anything touching sections 3, 5, 6 or 7.
4. **After every completed task, update `memory.md`** (format below). Also update it when you start a task, change files, or hit a blocker.
5. Do not create files outside the structure in `architecture.md` without asking.
6. Never run destructive commands (dropping databases, force pushes, deleting directories) without explicit approval.
7. Report honestly: what works, what is mocked, what is untested.

### `memory.md` format (create it at the start of Phase 0)

```
# Project memory

## Current focus
- Phase: <number and name>
- Task: <ticket or description>
- File(s) being worked on: <paths>
- Status: not started | in progress | blocked | in review

## Completed
- [YYYY-MM-DD] <what was done> (files: <paths>)

## In progress / next up
- <next 3 tasks in order>

## Decisions made (link to ADRs)
- <short decision> (docs/adr/NNN-title.md)

## Open questions / blockers
- <question> (owner, date)

## Known gaps and [VERIFY] items
- <item>
```

Keep entries short. Newest first under "Completed". Move finished items out of "In progress".

## 11. Definition of done (per task)

- [ ] Code follows module conventions and these rules
- [ ] Tests written and passing (including security tests where relevant)
- [ ] Lint, type check and security scans pass
- [ ] No secrets, PII or real data committed
- [ ] Errors use the standard envelope
- [ ] Audit log entries added where required
- [ ] Docs or ADR updated if a decision changed
- [ ] `memory.md` updated
