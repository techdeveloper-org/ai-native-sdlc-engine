# graph-orchestration-framework-comparison-core

**Library source:** `claude-global-library/skills/graph-orchestration-framework-comparison-core/SKILL.md` (148 lines)
**Status:** active

---

## 1. Mandate for this task

Do not change the orchestration framework. Record only why the current one is adequate.

## 2. Concrete actions

- LangGraph is already used and the reorder is expressible with its plain edges.
- No checkpointing or durability change is needed for this scope.
- A framework comparison is out of scope and must not be produced.
- State this explicitly so a later reviewer does not re-open it.

## 3. Constraints

Registry IDs: S453, S454, S455, S456

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

No framework change is proposed and the reason is recorded.

## 5. Bearing on deferred work

L3 may revisit durability for the audit chain.
