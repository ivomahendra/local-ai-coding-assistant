# ADR-0002: Incremental Delivery Over Exhaustive Experimentation

- Status: Accepted
- Date: 2026-12-15
- Scope: Development workflow, implementation limits, and experiment exit criteria

## Context

The project needs a working local AI Coding Assistant, not an endless sequence of isolated model and environment experiments. Early diagnostics are necessary to remove blockers, but they must not become the primary deliverable or prevent implementation of the application.

Some early defaults may be intentionally conservative. If they truncate useful work or create unnecessary friction, they should be reviewed rather than treated as permanent constraints.

## Decision

Adopt an incremental, delivery-oriented development workflow:

1. Prioritize a runnable end-to-end vertical slice over exhaustive subsystem tuning.
2. Use experiments only to answer a concrete engineering question, resolve a blocker, or validate a user-visible capability.
3. Time-box non-blocking investigations. Record the evidence, decision, and remaining uncertainty, then continue implementation.
4. Keep operational limits configurable. Use practical defaults appropriate to the expected workload; for example, a default limit of 500 may be raised to 750 when evidence shows the lower value causes avoidable truncation.
5. Separate adjustable defaults from hard safety boundaries. Output budgets, context budgets, retry counts, and agent iteration limits may be increased when needed, while explicit maximum ceilings, timeouts, cancellation, resource safeguards, and permission checks remain in place.
6. Test critical paths and regressions proportionately. Do not require exhaustive test coverage, repeated benchmark runs, or perfect optimization before proceeding to the next milestone.
7. Track deferred risks and revisit them when real usage or measurements show they are relevant.
8. After each meaningful increment, update implementation notes and roadmap status in the repository.

## Consequences

- The roadmap is a delivery sequence, not a reason to block progress on non-critical polish.
- Model selection can remain provisional while the first RAG and coding workflow is implemented.
- Defaults must be justified by actual workflow needs and remain configurable where practical.
- Security and user-consent boundaries are not relaxed by this policy.
- A feature is not considered complete merely because code exists; it must have a runnable path and targeted evidence that its core behavior works.

## Revisit when

- Increased limits cause memory pressure, runaway loops, excessive latency, or unsafe tool behavior.
- A deferred model/runtime issue blocks a real application workflow.
- The first end-to-end assistant slice exposes architectural constraints that require a new decision.
