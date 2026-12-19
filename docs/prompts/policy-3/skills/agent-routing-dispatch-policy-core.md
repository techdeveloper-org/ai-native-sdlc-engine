# agent-routing-dispatch-policy-core

**Library source:** `claude-global-library/skills/agent-routing-dispatch-policy-core/SKILL.md` (533 lines)
**Status:** advisory

---

## 1. Mandate for this task

The routing function is a deterministic lookup and that is correct; the defect is that the table is incomplete.

## 2. Concrete actions

- `preflight_fatal_failure` is a state for which no rule matches, so the router falls through to its default.
- Extend the route to a third outcome for the fatal case.
- Check the flag before the choice string, because the ask node writes force-continue.
- Do not introduce model-based routing for a static decision.

## 3. Constraints

Registry IDs: S371, S372, S373, S374, S375, S376, S377, S378, S379

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

The incomplete-table defect is recorded with the line that is the fall-through.

## 5. Bearing on deferred work

**L2 owns the third route and the halt node.**
