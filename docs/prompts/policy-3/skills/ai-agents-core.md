# ai-agents-core

**Library source:** `claude-global-library/skills/ai-agents-core/SKILL.md` (753 lines)
**Status:** active

---

## 1. Mandate for this task

Run this as a bounded, observable supervisor with fan-out where independent and hard caps everywhere.

## 2. Concrete actions

- Lanes with disjoint files may run in one dispatch; dependent lanes run sequentially.
- Every log line and handoff carries one correlation ID for this task.
- Each agent sees only its own scope.
- Never background an agent the user is meant to watch.

## 3. Constraints

Registry IDs: S492, S493, S494, S495, S496, S497, S498

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

One correlation ID appears throughout; no agent exceeds its iteration cap.

## 5. Bearing on deferred work

Nothing deferred.
