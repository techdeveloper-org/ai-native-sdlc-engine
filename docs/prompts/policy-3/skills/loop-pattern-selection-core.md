# loop-pattern-selection-core

**Library source:** `claude-global-library/skills/loop-pattern-selection-core/SKILL.md` (363 lines)
**Status:** advisory

---

## 1. Mandate for this task

Justify the pattern against the four axes per violation class, not per loop.

## 2. Concrete actions

- Observability is high; verifiability is high for BOM/disruptive/path and zero for non-UTF-8; reversibility is high via backup.
- The correct shape is an evaluator-gated refine with a hard cap, not a fixed-n loop.
- The non-UTF-8 class fails the verifiability screen and must route to manual review.
- Do not select a tree-search pattern for a deterministic filesystem fixer.

## 3. Constraints

Registry IDs: S331, S332, S333, S334, S335, S336, S337

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

Class-to-pattern routing is recorded, with the non-UTF-8 class excluded from retry.

## 5. Bearing on deferred work

**L1 owns the implementation.**
