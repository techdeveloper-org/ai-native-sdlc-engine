# testing-core

**Library source:** `claude-global-library/skills/testing-core/SKILL.md` (808 lines)
**Status:** active

---

## 1. Mandate for this task

Behaviour-level tests on `tmp_path`; never on the real `sys.stdout`. The three acceptance-critical negatives are: out-of-root write refused, reparse-point parent refused, and report-only findings not changing the verdict.

## 2. Concrete actions

- Test the contract, not the implementation: assert on state keys and filesystem effects.
- Do not assert on private helper names or temp-file names.
- Cover four categories per public node: happy, error, edge, regression.
- The existing eight preflight regression files must stay green.

## 3. Constraints

Registry IDs: S114, S115, S116, S117, S118, S119, S120

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

All new test files pass and the eight existing regression files are unchanged in outcome.

## 5. Bearing on deferred work

L1/L2 tests extend this contract set.
