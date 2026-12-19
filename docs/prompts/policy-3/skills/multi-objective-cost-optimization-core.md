# multi-objective-cost-optimization-core

**Library source:** `claude-global-library/skills/multi-objective-cost-optimization-core/SKILL.md` (530 lines)
**Status:** advisory

---

## 1. Mandate for this task

Frame the retry budget as resource allocation: no attempt should be spent on a class with zero fix capability.

## 2. Concrete actions

- Record the hard floor: permanent classes are excluded from retry.
- Rank remaining classes by violations-cleared per file-scanned.
- Note that the uncapped scan makes the cost denominator unbounded on large repositories.
- Add no bandit here; the policy is deterministic.

## 3. Constraints

Registry IDs: S392, S393, S394, S395, S396, S397, S398, S399, S400, S401

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

The floor exclusion is recorded and justified.

## 5. Bearing on deferred work

**L1 owns the allocation change.**
