# ADR-002: Custom Double-Entry Ledger inside Modular Monolith

- **Status:** Accepted
- **Date:** 2026-12-18

## Context
Flex Line requires an immutable, balanced double-entry ledger in integer paise (`BIGINT`) that participates in the same ACID database transaction as loan state transitions, audit log entries, and outbox events. External ledger services (e.g., Formance, Blnk) would add another service to operate and split transactions across network boundaries.

## Decision
We will implement a lightweight double-entry ledger module (`backend/app/modules/ledger/`) directly inside PostgreSQL 16 within our modular monolith, enforcing:
1. Integer paise (`BIGINT`) only—no floating-point money.
2. Per-transaction balance invariant (`SUM(DEBIT) == SUM(CREDIT)`).
3. Immutability via database `BEFORE UPDATE OR DELETE` triggers on `ledger_entries` (corrections use reversing entries).
4. Idempotency via unique `idempotency_key` per business event.
5. Non-negative balance enforcement for all account kinds except `lender` funding accounts.

## Consequences
- **Positive:** Atomic ACID consistency across loan lifecycle, ledger, audit log, and outbox; zero extra infrastructure for the hackathon demo; deterministic Hypothesis property testing.
- **Negative:** We own the ledger schema, trigger migrations, and reconciliation logic.
