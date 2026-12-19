# stop-condition-budget-control-core

**Library source:** `claude-global-library/skills/stop-condition-budget-control-core/SKILL.md` (616 lines)
**Status:** advisory

---

## 1. Mandate for this task

Replace the implicit stop rule with an explicit disjunction whose guards are latching and monotone.

## 2. Concrete actions

- Evaluate success before the counter so a final-pass fix is reported as a stop, not an abort.
- Record that the `errors` list grows each retry because the reducer is not idempotent, so context cost is cumulative.
- State the budget axis: attempts and accumulated error-list growth.
- Add no backoff to a local deterministic fixer.

## 3. Constraints

Registry IDs: S354, S355, S356, S357, S358, S359, S360, S361, S362

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

The disjunction is recorded with success taking precedence.

## 5. Bearing on deferred work

**L1 owns the implementation.**
