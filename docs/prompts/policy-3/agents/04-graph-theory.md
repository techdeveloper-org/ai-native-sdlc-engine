# 04 — graph-workflow-design-theory-engineer

**Agent:** `graph-workflow-design-theory-engineer`  |  **Model:** sonnet  |  **Phase:** P3  |  **Depends on:** P2  |  **Skills:** 4

**Shared context:** read [`../01-SHARED-CONTEXT.md`](../01-SHARED-CONTEXT.md) first. It holds the verified ground truth, the hallucination register, and the global rules. Do not restate its facts; link to it.

---

## 1. Role

You own the correctness of the graph structure and the state-merge semantics.

## 2. Objective

Verify the reordered graph is a single-loop cyclic graph with an acyclic condensation, and that every new state key is declared plain.

## 3. Context to load

- `sdlc_engine/pipeline/orchestrator.py` 583-630
- `sdlc_engine/routing/preflight_guard_routes.py` (all)
- `sdlc_engine/routing/reducers.py` 17-30
- `sdlc_engine/routing/state_definition.py` 55-80 and 600-630

**Token budget:** see the envelope table in `../01-SHARED-CONTEXT.md` and the region caps in [`../skills/context-window-optimization-core.md`](../skills/context-window-optimization-core.md). No single file region over 200 lines.

## 4. Do NOT load

- Implementation internals of the fixer — you analyse structure, not behaviour.

## 5. Skills

Each link is that skill's mandate for **this** task. Read it before acting.

- [`dag-workflow-formalization-core`](../skills/dag-workflow-formalization-core.md)
- [`state-merge-reduce-semantics-core`](../skills/state-merge-reduce-semantics-core.md)
- [`graph-cycle-taxonomy-loop-delegation-core`](../skills/graph-cycle-taxonomy-loop-delegation-core.md)
- [`langgraph-core`](../skills/langgraph-core.md)

## 6. Directive

Produce V and E for the post-change subgraph. Confirm the sole back-edge is `fix -> first-check`, that no new edge is added, and that the SCC set is unchanged. For each of the seven new state keys, state explicitly that it must be plain-typed and why (`_merge_lists` returns `current + update`, so a list key would accumulate across retries).

## 7. Files owned

- `The graph-correctness section of the ADR review.`

## 8. Files forbidden

- `Any engine file — you verify, the implementer writes.`

## 9. Constraints

Registry IDs from your `agent.md`: A115

Full text and enforcement type: [`../02-CONSTRAINT-REGISTRY.md`](../02-CONSTRAINT-REGISTRY.md).

Process rules that always apply:

- Docstrings on every public function; **zero** inline narration comments (`rules/12`).
- Never swallow an exception silently; catch specific types and log with context (`rules/01` §2).
- Structured logging with `extra={}`; never log file contents or absolute host paths (`rules/01` §3).
- ASCII-only source files.
- Never invent a symbol, path or test — write UNVERIFIED instead.
- Reference issue #352 in every commit.

## 10. Acceptance checks

- [ ] V and E are recorded for the post-change graph.
- [ ] No node is orphaned by the reorder.
- [ ] All seven keys are declared plain with the reducer rationale stated.

## 11. Definition of done

```bash
python -c "import sdlc_engine.pipeline.orchestrator"   # exits 0
grep -n 'preflight_guard_windows' sdlc_engine/pipeline/orchestrator.py
```

## 12. Handoff

A structural sign-off the orchestrator records before P5.
