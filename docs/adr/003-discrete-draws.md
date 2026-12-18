# ADR-003: Discrete Micro-Draws vs Revolving Credit Line

- **Status:** Accepted
- **Date:** 2026-12-18

## Context
Flex Line surfaces short-tenor working capital when a cash-flow gap is detected. Under RBI Digital Lending Directions 2025, each loan requires a Key Fact Statement (KFS), APR disclosure, and a cooling-off period, and Default Loss Guarantee (DLG) eligibility for open-ended revolving lines is uncertain **[VERIFY]**.

## Decision
Each accepted Flex Line offer creates a **discrete, closed-end micro-loan draw** with its own KFS, fixed APR, cooling-off window, and bounded repayment schedule, rather than an open-ended revolving credit line.

## Consequences
- **Positive:** Clear KFS and cooling-off per draw, clean double-entry accounting per loan ID, and alignment with RBI Digital Lending Directions 2025 **[VERIFY]**.
- **Negative:** Multiple concurrent draws create separate loan records (bounded by policy).
