# ADR-007: Variable Repayment Schedule with Fixed APR

- **Status:** Accepted
- **Date:** 2026-12-18

## Context
Fixed daily installments (EDI) sweep merchant cash on slow days, leaving kiranas and small shops unable to restock. However, varying the interest rate dynamically would make loan cost opaque.

## Decision
Flex Line **fixes the APR at offer time** and allows only the **daily repayment schedule** to float:
1. On normal days, `due = min(repay_pct * settlement, daily_cap, outstanding)`.
2. When `settlement < pause_threshold`, `due = 0` (loan enters `PAUSED`) and the schedule extends by one day.
3. Total extension days are strictly bounded by `max_tenor_days`.

## Consequences
- **Positive:** Merchants see a clear rupees-per-day cost and fixed APR upfront while being protected from cash crunches on slow days.
- **Negative:** Lenders experience slightly variable cash-collection timing within the bounded `max_tenor_days` window.
