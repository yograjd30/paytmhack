# ADR-005: Explain-Only LLM Gateway and Deterministic Fallback

- **Status:** Accepted
- **Date:** 2026-12-18

## Context
Flex Line serves merchants in English, Hindi, and Kannada, many of whom prefer plain-language spoken explanations over financial jargon. However, RBI AI guidance and DPDP Rules 2025 prohibit sending raw PII to external LLMs or allowing an LLM to make or alter credit decisions.

## Decision
All LLM interactions are isolated inside `backend/app/modules/explainer/`:
1. **Explain-only boundary:** The explainer receives only structured offer/decision numbers and reason codes; it has zero tool access and cannot approve, size, or modify any offer.
2. **PII scrubbing:** All free-text inputs are scrubbed via `core/logging.scrub_text` (email, phone, PAN, Aadhaar) and stripped of control/prompt-injection patterns before any outbound LLM call.
3. **Output validation & number matching:** LLM JSON output is validated against `ExplainerOutput`. Every numeric value in the generated text must match the input offer numbers; any mismatch, timeout, or provider outage immediately falls back to deterministic `en`/`hi`/`kn` templates.
4. **AI disclosure:** Every explanation includes the explicit AI disclosure notice.

## Consequences
- **Positive:** Zero PII egress, deterministic number accuracy, graceful degradation during LLM outages, and clear auditability.
- **Negative:** Slightly more constrained phrasing in fallback mode, which is acceptable for financial clarity.
