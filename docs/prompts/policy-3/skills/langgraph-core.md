# langgraph-core

**Library source:** `claude-global-library/skills/langgraph-core/SKILL.md` (639 lines)
**Status:** active

---

## 1. Mandate for this task

Use the framework's primitives correctly: conditional edges for routing, plain edges for sequencing, and a terminal node with no outgoing edge.

## 2. Concrete actions

- Conditional edges already exist at `orchestrator.py:607-624`; this change adds no new conditional edge.
- The reorder touches only plain edges and one retargeted back-edge.
- Do not introduce `Send` fan-out — the checks share state and are not incomparable.
- Preserve the existing `StateGraph(FlowState)` construction.

## 3. Constraints

Registry IDs: S420, S421, S422, S423, S424, S425, S426, S427

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

`python -c "import sdlc_engine.pipeline.orchestrator"` exits 0 and the compiled graph reaches merge.

## 5. Bearing on deferred work

L2 adds a terminal node; this file constrains how it may be added.
