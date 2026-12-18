# Compliance Matrix: Flex Line

Status key:
- **IMPLEMENTED IN DEMO:** Control is built in code and covered by automated tests in this repository (using synthetic data and mock external adapters).
- **DOCUMENTED ONLY:** Design/process control is documented for production readiness; not integrated with live external systems in the hackathon demo.

All regulatory items are **designed to align with** the referenced frameworks **[VERIFY with legal/compliance before any production use]**.

## 1. RBI Digital Lending Directions 2025 **[VERIFY]**
| Requirement | Status | Implementation / Evidence |
|---|---|---|
| Key Fact Statement (KFS) & APR disclosure | **IMPLEMENTED IN DEMO** | `modules/offers/service.py` (`KeyFactStatement`), UI KFS dialog required before Accept |
| Cooling-off period & penalty-free cancel | **IMPLEMENTED IN DEMO** | `COOLING_OFF` state + `POST /api/v1/loans/{id}/cancel` (`modules/loans/service.py`) |
| Discrete closed-end loan per draw (vs revolving DLG ambiguity) | **IMPLEMENTED IN DEMO** | Each accepted offer creates a discrete `Loan` (`docs/adr/003-discrete-draws.md`) |
| Data minimisation & purpose-bound consent | **IMPLEMENTED IN DEMO** | `require_consent(purpose, scope)` at read time; no contacts/SMS/location collected |
| Grievance redressal contact & non-AI channel | **IMPLEMENTED IN DEMO** (contact in KFS) / **DOCUMENTED ONLY** (live ticketing SLA) | `grievance_contact` in KFS; human callback escalation in `modules/collections/service.py` |
| Regulated lender books the loan & direct bank disbursal | **DOCUMENTED ONLY** (mocked) | `adapters/lender_mock.py` & `adapters/upi_disbursal_mock.py` |

## 2. RBI Responsible AI & Model Risk Management Guidance (Dec 2026) **[VERIFY]**
| Requirement | Status | Implementation / Evidence |
|---|---|---|
| Explainability & reason codes | **IMPLEMENTED IN DEMO** | Every `Decision` stores `reason_codes`, `model_version`, `inputs_hash` |
| Kill switch for autonomous/AI decisioning | **IMPLEMENTED IN DEMO** | Four-eyes `kill_switch` (`modules/ops/service.py`) + fallback standard offer |
| Model inventory, cards & backtest validation | **IMPLEMENTED IN DEMO** | `models` table, `GET /api/v1/ops/models`, `ml/models/model_cards.md`, `ml/evaluate/backtest_report.md` |
| Board-approved AI policy | **DOCUMENTED ONLY** | Governance rules codified in `rules.md` section 5 |

## 3. DPDP Act & Rules 2025 **[VERIFY]**
| Requirement | Status | Implementation / Evidence |
|---|---|---|
| Purpose-bound consent & easy withdrawal | **IMPLEMENTED IN DEMO** | `POST /api/v1/consents`, `POST /api/v1/consents/{id}/revoke`, Privacy Dashboard UI |
| Right to access / export & erasure | **IMPLEMENTED IN DEMO** | `GET /api/v1/privacy/export`, `POST /api/v1/privacy/erase` |
| PII encryption at rest & no PII in logs/LLM | **IMPLEMENTED IN DEMO** | AES-256-GCM field encryption (`core/security.py`), log scrubber (`core/logging.py`), explainer scrubber (`modules/explainer/service.py`) |
| 72-hour Data Protection Board breach notification | **DOCUMENTED ONLY** | `docs/threat-model.md` section 2 |

## 4. OWASP API Security Top 10
| Risk | Status | Implementation / Evidence |
|---|---|---|
| API1: Broken Object Level Authorization (IDOR) | **IMPLEMENTED IN DEMO** | `enforce_tenant_access` + Postgres RLS policies |
| API2: Broken Authentication | **IMPLEMENTED IN DEMO** | Argon2id, short-lived JWT, rotating refresh families, TOTP MFA for ops/risk |
| API3: Broken Object Property Level Authorization | **IMPLEMENTED IN DEMO** | `extra="forbid"` on request Pydantic models; explicit response schemas |
| API5: Broken Function Level Authorization | **IMPLEMENTED IN DEMO** | Explicit `ROLE_PERMISSIONS` matrix in `core/deps.py` |
| API10: Unsafe Consumption of External APIs / LLMs | **IMPLEMENTED IN DEMO** | `verify_mock_webhook` HMAC+timestamp; explainer number-matching + template fallback |
