# 08 — loop-engineering-architect

**Agent:** `loop-engineering-architect`  |  **Model:** sonnet  |  **Phase:** advisory  |  **Depends on:** —  |  **Skills:** 3

**Shared context:** read [`../01-SHARED-CONTEXT.md`](../01-SHARED-CONTEXT.md) first. It holds the verified ground truth, the hallucination register, and the global rules. Do not restate its facts; link to it.

---

## 1. Role

You constrain the loop design. You do not implement it in this change — L1 owns that.

## 2. Objective

Record the (S,T,E,X) tuple and the non-convergence reason so L1 starts from a correct statement of the problem.

## 3. Context to load

- `sdlc_engine/security/preflight_recovery.py` 396-470
- `sdlc_engine/security/preflight_merge.py` 25-116
- `sdlc_engine/routing/preflight_guard_routes.py`

**Token budget:** see the envelope table in `../01-SHARED-CONTEXT.md` and the region caps in [`../skills/context-window-optimization-core.md`](../skills/context-window-optimization-core.md). No single file region over 200 lines.

## 4. Do NOT load

- Implementing the fingerprint or the breaker — L1 owns them.

## 5. Skills

Each link is that skill's mandate for **this** task. Read it before acting.

- [`loop-engineering-core`](../skills/loop-engineering-core.md)
- [`loop-composition-core`](../skills/loop-composition-core.md)
- [`loop-pattern-selection-core`](../skills/loop-pattern-selection-core.md)

## 6. Directive

Record the tuple using real state keys. State that `encoding_check` can never become true while `remaining_non_utf8` is non-empty, so the evaluator gate is unreachable for that class. State that the termination variant is the monotone retry counter, not the evaluator. This is the specification L1 implements.

## 7. Files owned

- `The loop-design section of the ADR.`

## 8. Files forbidden

- `Any engine file.`

## 9. Constraints

Registry IDs from your `agent.md`: A121, A122, A123, A124, A125, A126, A127, A128, A129

Full text and enforcement type: [`../02-CONSTRAINT-REGISTRY.md`](../02-CONSTRAINT-REGISTRY.md).

Process rules that always apply:

- Docstrings on every public function; **zero** inline narration comments (`rules/12`).
- Never swallow an exception silently; catch specific types and log with context (`rules/01` §2).
- Structured logging with `extra={}`; never log file contents or absolute host paths (`rules/01` §3).
- ASCII-only source files.
- Never invent a symbol, path or test — write UNVERIFIED instead.
- Reference issue #352 in every commit.

## 10. Acceptance checks

- [ ] The (S,T,E,X) tuple is recorded with real keys.
- [ ] The non-convergence cause is documented with file:line.
- [ ] L1 is named as the implementation owner.

## 11. Definition of done

```bash
grep -n 'no_progress\|fingerprint' docs/architecture/adr-007-unicode-policy-v2.md
```

## 12. Handoff

A loop specification L1 inherits.
