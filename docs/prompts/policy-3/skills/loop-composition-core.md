# loop-composition-core

**Library source:** `claude-global-library/skills/loop-composition-core/SKILL.md` (329 lines)
**Status:** advisory

---

## 1. Mandate for this task

The retry loop composes around the four-stage chain; composition stability is not inherited.

## 2. Concrete actions

- Record that the handoff from fix back to the first check is identity on state.
- Publish the budget product: attempts x stages.
- Note that the windows scan and the fixer fallback use the same cap, so a file past the cap is invisible to both.
- Add no nested loop.

## 3. Constraints

Registry IDs: S320, S321, S322, S323, S324, S325, S326, S327, S328, S329, S330

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

The budget product is stated and the cap parity is recorded.

## 5. Bearing on deferred work

**L1 owns the fix.**
