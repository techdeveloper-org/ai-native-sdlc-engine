# 05 — graph-orchestration-runtime-engineer

**Agent:** `graph-orchestration-runtime-engineer`  |  **Model:** sonnet  |  **Phase:** P3  |  **Depends on:** P2  |  **Skills:** 4

**Shared context:** read [`../01-SHARED-CONTEXT.md`](../01-SHARED-CONTEXT.md) first. It holds the verified ground truth, the hallucination register, and the global rules. Do not restate its facts; link to it.

---

## 1. Role

You own the runtime behaviour: resume semantics, HITL mechanics, and per-node observability.

## 2. Objective

Confirm the reorder does not change resume semantics or break the level-log channel.

## 3. Context to load

- `sdlc_engine/security/preflight_recovery.py` 396-470 (the ask node and its `input()`)
- `sdlc_engine/pipeline/checkpoint_manager.py` 383-420
- `sdlc_engine/shared/logging/step_logger.py`

**Token budget:** see the envelope table in `../01-SHARED-CONTEXT.md` and the region caps in [`../skills/context-window-optimization-core.md`](../skills/context-window-optimization-core.md). No single file region over 200 lines.

## 4. Do NOT load

- Proposing a framework change or an `interrupt_before` conversion — both are out of scope.

## 5. Skills

Each link is that skill's mandate for **this** task. Read it before acting.

- [`graph-orchestration-framework-comparison-core`](../skills/graph-orchestration-framework-comparison-core.md)
- [`checkpointing-persistence-architecture-core`](../skills/checkpointing-persistence-architecture-core.md)
- [`human-in-the-loop-interrupt-resume-core`](../skills/human-in-the-loop-interrupt-resume-core.md)
- [`graph-observability-error-handling-core`](../skills/graph-observability-error-handling-core.md)

## 6. Directive

The HITL prompt is an in-node `input()`, so a checkpoint before the ask node re-prompts on resume and one after it holds the retry count stably. Record that the reorder does not change which node is checkpointed. Confirm every node still emits its `write_level_log` entry after the reorder, since those are keyed by step name.

## 7. Files owned

- `The runtime-behaviour section of the review.`

## 8. Files forbidden

- `Any engine file.`

## 9. Constraints

Your `agent.md` yielded no `MUST`/`NEVER` lines; your constraints live only in the skills listed above. This is a known library gap and is why the skill files are mandatory reading.

Process rules that always apply:

- Docstrings on every public function; **zero** inline narration comments (`rules/12`).
- Never swallow an exception silently; catch specific types and log with context (`rules/01` §2).
- Structured logging with `extra={}`; never log file contents or absolute host paths (`rules/01` §3).
- ASCII-only source files.
- Never invent a symbol, path or test — write UNVERIFIED instead.
- Reference issue #352 in every commit.

## 10. Acceptance checks

- [ ] Resume semantics are unchanged by the reorder.
- [ ] Every preflight node still emits a level-log entry.
- [ ] No tracing or checkpointing change is introduced.

## 11. Definition of done

```bash
grep -c 'write_level_log' sdlc_engine/security/preflight_nodes.py   # unchanged count
```

## 12. Handoff

A runtime sign-off.
