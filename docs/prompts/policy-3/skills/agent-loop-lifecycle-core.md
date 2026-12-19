# agent-loop-lifecycle-core

**Library source:** `claude-global-library/skills/agent-loop-lifecycle-core/SKILL.md` (606 lines)
**Status:** advisory

---

## 1. Mandate for this task

Make the terminal outcome taxonomy explicit and map it onto real branches.

## 2. Concrete actions

- Today success and force-continue collapse into two strings; `preflight_fatal_failure` and `preflight_max_attempts_reached` are set and never read.
- Define the four outcomes and which state write produces each.
- Size the cap from a measured fix-success probability rather than asserting 3.
- Never report an abort as a stop.

## 3. Constraints

Registry IDs: S338, S339, S340, S341, S342, S343, S344, S345

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

The outcome taxonomy is recorded and each member names the state key that produces it.

## 5. Bearing on deferred work

**L2 owns the terminal halt node.**
