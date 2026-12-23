# 06 — multi-agent-graph-orchestration-engineer

**Agent:** `multi-agent-graph-orchestration-engineer`  |  **Model:** sonnet  |  **Phase:** P3  |  **Depends on:** P2  |  **Skills:** 4

**Shared context:** read [`../01-SHARED-CONTEXT.md`](../01-SHARED-CONTEXT.md) first. It holds the verified ground truth, the hallucination register, and the global rules. Do not restate its facts; link to it.

---

## 1. Role

You own the decision about parallelism and the deadlock/livelock classification.

## 2. Objective

Confirm the checks stay sequential in this change and that the loop cannot deadlock.

## 3. Context to load

- `sdlc_engine/pipeline/orchestrator.py` 583-630
- `sdlc_engine/security/preflight_nodes.py` 84-345

**Token budget:** see the envelope table in `../01-SHARED-CONTEXT.md` and the region caps in [`../skills/context-window-optimization-core.md`](../skills/context-window-optimization-core.md). No single file region over 200 lines.

## 4. Do NOT load

- Proposing `Send` fan-out — the checks share state and are not incomparable.

## 5. Skills

Each link is that skill's mandate for **this** task. Read it before acting.

- [`fan-out-fan-in-synchronization-core`](../skills/fan-out-fan-in-synchronization-core.md)
- [`dynamic-routing-supervisor-pattern-core`](../skills/dynamic-routing-supervisor-pattern-core.md)
- [`hierarchical-subgraph-agent-handoff-core`](../skills/hierarchical-subgraph-agent-handoff-core.md)
- [`multi-agent-cycle-safety-deadlock-core`](../skills/multi-agent-cycle-safety-deadlock-core.md)

## 6. Directive

Record why parallelisation is rejected: the fixer reads all three result sets, `node_unicode_fix` mutates process-global streams and would race another node's logging, `level_durations` has no reducer, and merge wall-clock would become scheduler-dependent. Record that the loop cannot deadlock (no node waits on another) but can livelock by re-running an unchanged failure — which is L1's concern.

## 7. Files owned

- `The parallelism section of the review.`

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

- [ ] Sequential execution is preserved and the rationale recorded.
- [ ] The livelock-versus-deadlock classification is recorded, with L1 named as owner.

## 11. Definition of done

```bash
grep -n 'add_edge' sdlc_engine/pipeline/orchestrator.py | head -20
```

## 12. Handoff

A sign-off plus the recorded rationale for the next reviewer.
