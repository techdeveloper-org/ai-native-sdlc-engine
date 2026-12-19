# agent-reliability-core

**Library source:** `claude-global-library/skills/agent-reliability-core/SKILL.md` (622 lines)
**Used by:** reliability-auditor
**Status:** active

---

## 1. Mandate for this task

Audit for cascade failure and contract compliance before commit.

## 2. Concrete actions

- Check that a containment rejection aborts one file, never the run.
- Check that new state keys are declared in both `state_definition.py` and `step_keys.py`.
- Check that report-only findings cannot reach the pass/fail decision.
- Check that the reorder's retry edge targets the first check, not a middle node.

## 3. Constraints

Registry IDs: S299, S300, S301, S302, S303, S304, S305, S306, S307, S308

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

A pre-commit checklist of five verifiable items, each with its command.

## 5. Bearing on deferred work

L2 (halt node) inherits the cascade analysis.
