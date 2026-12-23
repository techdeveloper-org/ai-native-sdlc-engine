# graph-observability-error-handling-core

**Library source:** `claude-global-library/skills/graph-observability-error-handling-core/SKILL.md` (140 lines)
**Status:** active

---

## 1. Mandate for this task

Per-node observability granularity must survive the reorder.

## 2. Concrete actions

- `write_level_log` call sites must keep working after the reorder; they are keyed by step name, not position.
- `level_durations` is written by merge and has no reducer.
- Add no span-per-node tracing in this change.
- Record which node owns which log channel.

## 3. Constraints

Registry IDs: S469, S470, S471, S472, S473, S474, S475

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

Every node still emits its level-log entry after the reorder.

## 5. Bearing on deferred work

P1 may add timing breakdowns.
