# hierarchical-subgraph-agent-handoff-core

**Library source:** `claude-global-library/skills/hierarchical-subgraph-agent-handoff-core/SKILL.md` (146 lines)
**Status:** active

---

## 1. Mandate for this task

The preflight guard is a subgraph; the handoff to Level 1 is the boundary this change can move.

## 2. Concrete actions

- The exit edge to `level1_session` is unchanged in this scope.
- The reorder must not alter which node is the subgraph entry point.
- The retry edge is internal to the subgraph and may be retargeted freely.
- Add no nested subgraph.

## 3. Constraints

Registry IDs: S443, S444, S445, S446, S447

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

Entry and exit edges are unchanged; only internal ordering and the back-edge move.

## 5. Bearing on deferred work

L2 adds a terminal exit; this file constrains that it remains a boundary node.
