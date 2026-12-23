# fan-out-fan-in-synchronization-core

**Library source:** `claude-global-library/skills/fan-out-fan-in-synchronization-core/SKILL.md` (152 lines)
**Status:** active

---

## 1. Mandate for this task

Do not parallelise the three checks in this change.

## 2. Concrete actions

- They are state-key-disjoint but not incomparable: the fixer reads all three result sets.
- `node_unicode_fix` mutates process-global streams and would race another node's logging.
- `level_durations` has no reducer, so parallel writes are a lost update.
- Sequential execution is the correct shape here.

## 3. Constraints

Registry IDs: S428, S429, S430, S431, S432, S433, S434, S435, S436

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

The sequential order is preserved and the rationale is recorded.

## 5. Bearing on deferred work

P1 may revisit only after the reducer problems are resolved.
