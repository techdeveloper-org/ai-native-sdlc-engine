# differential-context-routing-core

**Library source:** `claude-global-library/skills/differential-context-routing-core/SKILL.md` (484 lines)
**Used by:** context-engineering-agent
**Status:** active

---

## 1. Mandate for this task

Route deltas per agent rather than whole files. The change is ~15 edited symbols plus 3 new modules.

## 2. Concrete actions

- Delta for pass n = symbols changed in pass n-1 plus symbols matched by a reference grep.
- Set theta per role: security auditor 0.80, implementer 0.60, QA 0.50 (test names at name level only).
- On iteration 2+, if a region is unchanged, send "context current as of pass N" rather than resending it.
- Never re-send `encoding_scan.py` bodies to an agent that already received them.

## 3. Constraints

Registry IDs: S241, S242, S243, S244, S245, S246, S247, S248, S249

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

A handoff record shows each agent received only the delta, with unchanged regions marked current.

## 5. Bearing on deferred work

R1 (fixer split) inherits delta routing, since splitting will touch the same symbols repeatedly.
