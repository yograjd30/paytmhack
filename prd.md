# PRD: Flex Line

> Sales-linked micro-credit that shows up when a merchant's cash gap opens, and repays in step with their sales.
> Built for the Paytm Build for India AI Hackathon (themes: "Credit that shows up at the right moment" and "Credit for the merchant and the micro-enterprise").

Status: Draft v1 | Owner: Yograj | Items marked **[VERIFY]** are unconfirmed and must be checked before they appear in the pitch.

---

## 1. What we are building

Flex Line is a merchant-credit product for small businesses that already take UPI payments through Paytm. It has four parts:

1. **Gap detector** (the AI core). It forecasts the next 14 days of settlement cash flow and spots a probable shortfall (a supplier payment, a festival stock-up) before it happens.
2. **Right-sized micro-draws.** Eligibility is pre-approved. When a gap is detected, the merchant is offered a small, short-tenor loan sized to the gap, not to their maximum limit. Each draw is its own loan.
3. **Flexible repayment.** Repayment is a percentage of settlements with a daily cap. It pauses automatically on slow days, and the tenor can extend within a bound. The APR stays the same, and cost is shown in rupees per day.
4. **Trust layer.** Plain-language, voice-first explanations in the merchant's language. Early-warning repayment holidays before delinquency, human callback when things go wrong, and a visible privacy and consent dashboard.

An LLM only **explains** decisions. A deterministic rules engine plus an ML risk model **makes** them.

## 2. Problem

| Observation | Source / status |
|---|---|
| Paytm's lending reaches only about 7% of its subscription merchant base (about 6% a year earlier). | Inc42, "Payments vs Lending" **[VERIFY]** |
| Management says lender capital is not the constraint; finding the right demand for profitable credit is. | Inc42 **[VERIFY]** |
| Merchant loans from Paytm, PhonePe and BharatPe commonly recover through fixed daily installments from UPI settlements. In slow weeks this can leave too little working capital. | Industry articles; one advocacy source **[VERIFY, test in pilot]** |
| Offers are pushed limits, not tied to a detected cash-gap event. | Our reading of public material **[VERIFY]** |
| Only 41% of registered MSMEs have ever accessed formal credit, and the new-to-credit share of originations fell from 52% to 42%. | MSME Pulse, July 2026 **[VERIFY]** |
| Paytm's DLG (default loss guarantee) share of disbursements is rising and DLG costs rise from Q3 FY27. | Paytm Q2 FY27 earnings **[VERIFY]** |

**Problem statement:** Small merchants do not trust or keep using credit that feels rigid and badly timed. Paytm cannot grow lending coverage profitably without better timing, better repayment design and lower losses.

## 3. Target users

### 3.1 Primary user: the merchant
- **Who:** Owner-operator of a kirana, pharmacy, or small wholesale shop. Takes UPI via a Paytm Soundbox. Has 12+ months of settlement history and a recurring supplier payment cycle. Comfortable on a basic Android phone. Prefers Kannada, Hindi or English, and often voice over text.
- **Persona (illustrative):** Ramesh, 42, runs a kirana in Bengaluru. Sales swing with the weekday and with festivals. Pays his distributor weekly. Has been burned by loans that took money out of every day's sales, including bad days.
- **The moment:** The 3 to 10 days before a supplier payment or festival stock-up, when his forecast cash falls short of what he must pay. Not the day he happens to open an app.
- **What he needs:** Money that arrives before the gap, a cost he can understand in rupees per day, and repayment that does not strangle slow days.

### 3.2 Secondary users
| User | Needs |
|---|---|
| Ops / risk analyst (Paytm side) | See portfolio health, the pilot kill metric, drill into a decision's reason codes, trigger the kill switch. |
| Lender partner (read-only) | See draws, repayments and delinquency for loans on their books. |
| Compliance / auditor | Tamper-evident audit trail, consent records, model inventory. |

### 3.3 Out of scope users
Consumers and salaried individuals. (Postpaid already serves that space, so there is less whitespace.)

## 4. Features

Priority: **P0** = must work in the demo, **P1** = should have, **P2** = nice to have. Area: BE backend, SEC security/privacy, ML, FE frontend.

### 4.1 Merchant data and consent
| ID | Feature | Pri | Area |
|---|---|---|---|
| FR-001 | Synthetic merchant and settlement data generator (weekday, seasonal, festival patterns, shocks). Clearly labelled synthetic. | P0 | BE/ML |
| FR-002 | Purpose-bound consent: per-purpose, per-scope, with expiry. Withdrawal as easy as giving. | P0 | BE/SEC |
| FR-003 | Merchant privacy dashboard: what data is used for what, revoke, export, delete. | P0 | FE/SEC |
| FR-004 | Data minimisation: only fields required for the declared purpose are read. | P0 | BE/SEC |

### 4.2 Intelligence
| ID | Feature | Pri | Area |
|---|---|---|---|
| FR-010 | 14-day settlement forecast with uncertainty band. | P0 | ML |
| FR-011 | Gap detector: flags a probable shortfall and sizes the draw to the gap. | P0 | ML/BE |
| FR-012 | Decision engine: policy rules + risk model, every decision has reason codes. | P0 | BE/ML |
| FR-013 | Fallback mode: if AI is off or fails, system reverts to a standard flat daily-installment offer. | P0 | BE |
| FR-014 | Fraud signals: circular-transaction and velocity checks on settlement history. | P1 | BE/ML |

### 4.3 Loan lifecycle
| ID | Feature | Pri | Area |
|---|---|---|---|
| FR-020 | Offer generation with key fact statement (APR, total cost, schedule bounds). | P0 | BE |
| FR-021 | Cooling-off period and cancel flow. | P0 | BE |
| FR-022 | Draw lifecycle state machine (offered, accepted, cooling-off, disbursed, repaying, paused, closed, defaulted). | P0 | BE |
| FR-023 | Double-entry ledger with immutable entries, integer paise. | P0 | BE |
| FR-024 | Flexible repayment engine: percent-of-settlement, daily cap, auto-pause, bounded tenor extension. | P0 | BE |
| FR-025 | Direct-to-supplier payout (mocked). Falls back to disbursal to merchant account. **[VERIFY regulatory]** | P2 | BE |
| FR-026 | Reconciliation job: ledger vs mock settlements and mock disbursals. | P1 | BE |

### 4.4 Collections and trust
| ID | Feature | Pri | Area |
|---|---|---|---|
| FR-030 | Early warning: settlements track well below forecast, then a repayment holiday is offered before delinquency. | P0 | BE/ML |
| FR-031 | Human callback escalation after repeated slow weeks. | P1 | BE |
| FR-032 | Plain-language explainer in English, Hindi, Kannada (text + voice). LLM explains only. | P0 | BE/FE |
| FR-033 | Cost shown in rupees per day alongside APR. | P0 | FE/BE |
| FR-034 | Non-AI channel option and grievance flow for AI-assisted decisions. | P1 | BE/FE |

### 4.5 Ops, governance and demo
| ID | Feature | Pri | Area |
|---|---|---|---|
| FR-040 | Ops console: portfolio metrics, pilot kill metric, decision drill-down. | P0 | FE/BE |
| FR-041 | Kill switch with four-eyes approval that disables AI decisioning globally or per segment. | P0 | BE/SEC |
| FR-042 | Tamper-evident audit log (hash chain) for decisions, consents, config changes. | P0 | BE/SEC |
| FR-043 | Model inventory page: version, features, validation results, tier. | P1 | BE/FE |
| FR-044 | "Slow Week" demo: same merchant, same week, standard installments vs Flex Line, side by side. | P0 | FE/BE |
| FR-045 | Pilot simulator: randomised control vs Flex Line over simulated weeks. | P1 | ML/BE |

## 5. Non-functional requirements

| ID | Requirement |
|---|---|
| NFR-001 | **Security first:** every endpoint authenticated and authorised; tenant isolation via Postgres row-level security; no secrets in code. |
| NFR-002 | **Privacy first:** no PII in logs, no PII to the LLM, field-level encryption for PII at rest, retention schedule enforced. |
| NFR-003 | **Correctness:** ledger debits equal credits at all times, no float money, idempotent writes. |
| NFR-004 | **Explainability:** every decision has reason codes and a stored model version. |
| NFR-005 | **Auditability:** all state changes traceable to an actor and a time. |
| NFR-006 | **Latency:** offer generation under 2 s p95 on demo hardware; page loads under 3 s on a mid-range Android on 4G. |
| NFR-007 | **Resilience:** AI or LLM outage must not block repayment, ledger or consent operations. |
| NFR-008 | **Accessibility:** WCAG 2.1 AA, voice alternative for key flows, low-literacy-friendly copy. |

## 6. Regulatory and compliance constraints

Design to these. Confirm exact text before claiming compliance in the pitch.

- **RBI Digital Lending Directions 2025:** key fact statement and APR disclosure, minimum cooling-off, DLG cap of 5%, data minimisation with consent, grievance redressal, regulated lender holds the loan (we act as a lending service provider). Possible limit on DLG for revolving credit, so each draw is a discrete loan **[VERIFY]**.
- **RBI AI guidance (10 Dec 2026) and Model Risk Management guidance (3 Dec 2026):** board-approved AI policy, human oversight, explainability, non-AI channel option, kill switches for autonomous agents, accountability for third-party AI.
- **DPDP Act and Rules 2025:** purpose-bound consent, easy withdrawal, retention and erasure, breach report to the Data Protection Board within 72 hours, grievance response within 90 days. Consent-manager rules from 13 Nov 2026, most other obligations from 13 May 2027. We build to the stricter future state.

## 7. Success metrics and kill criteria

**Pilot design (simulated for the hackathon):** about 2,000 merchants for 8 weeks, randomised against a standard daily-installment offer.

| Type | Metric | Target (tune later) |
|---|---|---|
| Primary success | 90-day repeat-draw rate | Higher than control |
| Primary success | Share of draws taken inside the detected gap window | Clearly above standard-offer acceptance in the same window |
| Guardrail | 30-day delinquency | Not worse than control by about 1 pp |
| Trust | Merchant-reported understanding of cost (in-app prompt) | High majority |
| **Kill** | 30-day delinquency worse than control by more than about 1 pp, **or** gap-window acceptance not above the standard offer | Stop and review |

## 8. Demo path (5 minutes)

1. **Persona and moment:** Ramesh, three days before a distributor payment.
2. **Gap alert:** forecast chart shows a shortfall; Soundbox simulator speaks the offer in Kannada.
3. **Offer and consent:** key fact statement, rupees-per-day cost, cooling-off, consent scopes.
4. **Draw and ledger:** mock disbursal, ledger entries appear.
5. **Slow Week:** split screen. Standard installments sweep a slow day. Flex Line caps and pauses. Closing cash compared.
6. **Early warning:** settlements run below forecast, so a repayment holiday is offered before default.
7. **Ops console:** kill metric, decision reason codes, kill switch with four-eyes approval. Flip AI off and show the fallback.
8. **Privacy:** revoke consent, show downstream effect and audit trail.

## 9. Non-goals

- Real money movement, real KYC or any production integration. All external systems are mocks.
- A consumer credit product.
- Training on real merchant data.
- Claiming regulatory approval or Paytm partnership.

## 10. Risks

| Risk | Mitigation |
|---|---|
| Synthetic data hides real-world messiness | Add noise and shocks, state the limitation openly in the pitch. |
| Lender appetite for flexible schedules | Bound the extension and cap; show loss simulation. |
| Circular transactions inflate settlements | Fraud checks (FR-014), cap early limits. |
| Cluster or seasonal shocks | Stress-test in the pilot simulator. |
| LLM leaks PII or is prompt-injected | Gateway with scrubbing, allowlisted templates, no tool access. |
| Regulatory misreading | Keep a [VERIFY] list, label demo-only controls as such. |

## 11. Assumptions and open questions

- Hackathon deadline, team size and exact judging criteria are not yet confirmed.
- Whether direct-to-supplier disbursal is allowed under the RBI directions is unconfirmed.
- Whether DLG can cover revolving credit is unconfirmed (secondary source only).
- Exact Paytm figures (7%, 1.64 crore merchants) need a final check against the latest earnings release.

## 12. Sources to re-check

- Inc42, "Payments Vs Lending: The Tale Of Paytm's Two Engines": https://inc42.com/features/payments-vs-lending-the-tale-of-paytms-two-engines/
- Paytm Q2 FY27 earnings presentation (paytm.com investor relations)
- RBI Digital Lending Directions 2025 (rbi.org.in)
- RBI Responsible AI guidance coverage: https://www.business-standard.com/finance/news/rbi-seeks-board-approved-ai-policies-kill-switches-for-autonomous-agents-126121001227_1.html
- DPDP Rules 2025 timeline overview: https://www.legal500.com/intelligence/india/privacy/a-closer-look-at-the-dpdp-rules-2025
