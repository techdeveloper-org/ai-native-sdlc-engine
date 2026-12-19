# code-quality-math-foundations-core

**Library source:** `claude-global-library/skills/code-quality-math-foundations-core/SKILL.md` (184 lines)
**Status:** active

---

## 1. Mandate for this task

Supply an honest metric basis; thresholds are triage signals, not bare gates.

## 2. Concrete actions

- Report cognitive complexity separately from McCabe for the two largest functions — nesting makes the fixer score far above its branch count.
- Any composite score must state normalisation and weights.
- A LOC ceiling must be a report plus human review, not a hard gate.
- Do not attribute a maintainability index to Hall; cite the correct authors.

## 3. Constraints

Registry IDs: S483, S484, S485, S486, S487, S488, S489, S490, S491

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

Every reported metric names its method, normalisation and weights.

## 5. Bearing on deferred work

R1 inherits the metric basis when splitting the fixer.
