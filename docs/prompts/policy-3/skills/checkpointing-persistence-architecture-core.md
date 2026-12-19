# checkpointing-persistence-architecture-core

**Library source:** `claude-global-library/skills/checkpointing-persistence-architecture-core/SKILL.md` (156 lines)
**Status:** advisory

---

## 1. Mandate for this task

A kill between a file write and a checkpoint re-runs the fixer on already-mutated files.

## 2. Concrete actions

- The BOM guard no-ops correctly on a second pass; the shortcut at `:619-623` reuses stale target lists.
- The audit trail re-appends on resume.
- Record this as a known resume property, not a defect fixed here.
- Add no per-file fingerprints in this change.

## 3. Constraints

Registry IDs: S457, S458, S459, S460, S461, S462, S463

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

The resume behaviour is documented with the exact lines involved.

## 5. Bearing on deferred work

**L1 owns `preflight_fix_fingerprints`.**
