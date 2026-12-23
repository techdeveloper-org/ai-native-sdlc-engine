# message-queues-core

**Library source:** `claude-global-library/skills/message-queues-core/SKILL.md` (947 lines)
**Status:** active

---

## 1. Mandate for this task

The retry budget is a consumer delivery limit and must have exactly one owner.

## 2. Concrete actions

- Delete the duplicated literal in `preflight_guard_routes.py` and import `MAX_PREFLIGHT_ATTEMPTS` from `preflight_merge.py:25`.
- Reconcile the `<=` in routes with the `>` in the ask node so both yield the same number of fix executions.
- Make the fixer idempotent: it already skips already-clean files at `:643-644` and `:736-738`.
- Do not introduce a broker; the loop is in-process.

## 3. Constraints

Registry IDs: S075, S076, S077, S078, S079, S080, S081, S082

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

`grep -rn "MAX_PREFLIGHT_ATTEMPTS *=" sdlc_engine/` returns exactly one assignment.

## 5. Bearing on deferred work

L1 owns poison-message handling and the dead-letter (HITL) path.
