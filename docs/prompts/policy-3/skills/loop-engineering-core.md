# loop-engineering-core

**Library source:** `claude-global-library/skills/loop-engineering-core/SKILL.md` (366 lines)
**Status:** advisory

---

## 1. Mandate for this task

Every designed loop must be expressed as a complete (S,T,E,X) tuple. The current exit predicate is reachable only through the counter for one class.

## 2. Concrete actions

- Record the tuple: S is the preflight state block; T is merge o unicode o encoding o windows plus the retry edge; E is the violation count; X is the five-disjunct exit.
- Note that `encoding_check` can never become true while `remaining_non_utf8` is non-empty (`preflight_recovery.py:859-865`), so the evaluator gate is unreachable for that class.
- State that the termination variant is the monotone retry counter, not the evaluator.
- Do not implement loop changes here — this file constrains L1.

## 3. Constraints

Registry IDs: S312, S313, S314, S315, S316, S317, S318, S319

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

The tuple is recorded and the non-convergence reason is documented with file:line.

## 5. Bearing on deferred work

**L1 owns the implementation.** This file defines what L1 must satisfy.
