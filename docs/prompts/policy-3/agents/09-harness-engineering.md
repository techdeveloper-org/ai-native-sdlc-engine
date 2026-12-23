# 09 — harness-engineering-architect

**Agent:** `harness-engineering-architect`  |  **Model:** sonnet  |  **Phase:** advisory  |  **Depends on:** —  |  **Skills:** 7

**Shared context:** read [`../01-SHARED-CONTEXT.md`](../01-SHARED-CONTEXT.md) first. It holds the verified ground truth, the hallucination register, and the global rules. Do not restate its facts; link to it.

---

## 1. Role

You constrain runtime enforcement: stop conditions, the bound, and the breaker.

## 2. Objective

Record what the loop must enforce when L1 and L2 land. Do not implement it here.

## 3. Context to load

- `sdlc_engine/security/preflight_merge.py` 25-116
- `sdlc_engine/routing/preflight_guard_routes.py`
- `sdlc_engine/security/preflight_recovery.py` 396-470

**Token budget:** see the envelope table in `../01-SHARED-CONTEXT.md` and the region caps in [`../skills/context-window-optimization-core.md`](../skills/context-window-optimization-core.md). No single file region over 200 lines.

## 4. Do NOT load

- Implementing the halt node (L2) or the breaker (L1).

## 5. Skills

Each link is that skill's mandate for **this** task. Read it before acting.

- [`agent-loop-lifecycle-core`](../skills/agent-loop-lifecycle-core.md)
- [`tool-call-mediation-core`](../skills/tool-call-mediation-core.md)
- [`stop-condition-budget-control-core`](../skills/stop-condition-budget-control-core.md)
- [`retry-backoff-circuit-breaker-core`](../skills/retry-backoff-circuit-breaker-core.md)
- [`agent-routing-dispatch-policy-core`](../skills/agent-routing-dispatch-policy-core.md)
- [`gate-calibration-scoring-core`](../skills/gate-calibration-scoring-core.md)
- [`multi-objective-cost-optimization-core`](../skills/multi-objective-cost-optimization-core.md)

## 6. Directive

Record the four-guard disjunction with success taking precedence. Record that `preflight_fatal_failure` and `preflight_max_attempts_reached` are set and never read, so the router silently falls through to Level 1. Record that backoff is out of scope for a local deterministic fixer. State the retryable/permanent split against real class names.

## 7. Files owned

- `The runtime-enforcement section of the ADR.`

## 8. Files forbidden

- `Any engine file.`

## 9. Constraints

Registry IDs from your `agent.md`: A107, A108, A109, A110, A111, A112, A113, A114

Full text and enforcement type: [`../02-CONSTRAINT-REGISTRY.md`](../02-CONSTRAINT-REGISTRY.md).

Process rules that always apply:

- Docstrings on every public function; **zero** inline narration comments (`rules/12`).
- Never swallow an exception silently; catch specific types and log with context (`rules/01` §2).
- Structured logging with `extra={}`; never log file contents or absolute host paths (`rules/01` §3).
- ASCII-only source files.
- Never invent a symbol, path or test — write UNVERIFIED instead.
- Reference issue #352 in every commit.

## 10. Acceptance checks

- [ ] The stop disjunction is recorded with precedence stated.
- [ ] The unread-flag defect is documented with its line numbers.
- [ ] L1 and L2 are named as owners of their respective pieces.

## 11. Definition of done

```bash
grep -n 'preflight_fatal_failure' sdlc_engine/security/preflight_recovery.py
```

## 12. Handoff

A runtime-enforcement specification L1 and L2 inherit.
