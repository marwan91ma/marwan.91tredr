# MITS NEXUS 2027 — Architecture Blueprint

## Product objective
Build a research-first, risk-governed, multi-strategy trading platform. The system must establish measurable statistical evidence before any strategy is eligible for execution. No profitability or performance outcome is guaranteed.

## Approved baseline decisions
- Architecture: hybrid — modular core first, separately deployable adapters/services only when operationally justified.
- Primary objective: quantitative edge validation.
- Autonomy: controlled autonomy; automated execution is DEMO-only by default. LIVE requires a separate, explicit human authorization workflow and is not implemented in this foundation.
- Initial research market: XAUUSD. Other symbols are added only after data and execution validation.
- UI language: Arabic-first with English support and correct RTL/LTR behavior.
- GitHub is the source of truth. Work is isolated to `feature/mits-testing-center-bootstrap`; do not modify `main`.

## System boundaries
1. Market Data: broker and historical-data adapters, timestamp normalization, quality checks, immutable raw snapshots.
2. Market Intelligence: economic calendar and news ingestion with provenance and freshness metadata.
3. Regime Detection: deterministic, testable market-state classification.
4. Strategy Registry: versioned strategies with explicit entry, exit, sizing, regime and invalidation rules.
5. Signal Evaluation: combines strategy outputs without treating model consensus as proof.
6. AI Research Gateway: optional advisory analysis only; model output is untrusted input and cannot authorize orders.
7. Portfolio Manager: exposure, correlation and allocation constraints.
8. Risk Governor: independent fail-closed policy gate.
9. Execution Gateway: broker adapter, idempotent order intents, reconciliation and DEMO-only initial policy.
10. Position Manager: order/position lifecycle and protective controls.
11. Research Lab: reproducible backtests, out-of-sample, walk-forward, Monte Carlo and stress tests.
12. Audit & Operations: structured logs, health checks, secrets management, recovery and incident records.

## Non-negotiable safety invariants
- Missing, stale, malformed or inconsistent market/account data means NO TRADE.
- Risk checks are performed immediately before every order submission.
- AI output can never bypass Risk Governor.
- No martingale, loss-chasing, or automatic risk escalation.
- No live-order implementation in Phase 1.
- DEMO and LIVE credentials/configuration must never be silently interchangeable.
- Every decision has a traceable decision ID, policy version and reason code.
- Strategy changes are versioned and must pass independent validation before promotion.

## Initial repository layout
```text
nexus/
  domain.py
  risk/governor.py
tests/nexus/
  test_risk_governor.py
NEXUS_2027/
  ARCHITECTURE_BLUEPRINT_AR.md
  PHASE_1_ACCEPTANCE_AR.md
```

## Delivery gates
A phase is complete only when its acceptance tests pass in CI and its limitations are documented. A green syntax check alone is not evidence of trading correctness. No strategy is promoted based on in-sample backtest results alone.

## Phase 1 scope
- Establish typed domain contracts.
- Implement a deterministic, fail-closed risk governor.
- Add unit tests for allow/deny paths.
- Add architecture and acceptance documentation.
- Keep the existing MITS V8 application intact while the new core is built alongside it.
