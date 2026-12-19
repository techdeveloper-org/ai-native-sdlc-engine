# mutation-testing-core

**Library source:** `claude-global-library/skills/mutation-testing-core/SKILL.md` (478 lines)
**Status:** active

---

## 1. Mandate for this task

The suite must kill the mutants this change invites: comparator flips in containment, the retry bound, the merge conjunction, and deletion of post-fix verification.

## 2. Concrete actions

- Kill the containment mutant: an out-of-root target is refused while an in-root sibling is still fixed.
- Kill the retry-bound flip: exactly N routes to fix, N+1 does not.
- Kill the merge conjunction flip: each single failing flag yields FAILED.
- Kill deletion of the post-fix `scan_file` verification at `preflight_recovery.py:665`.

## 3. Constraints

Registry IDs: S152, S153, S154, S155, S156, S157, S158, S159, S160, S161, S162

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

Every listed mutant class has a test that fails when the mutant is introduced.

## 5. Bearing on deferred work

L1 inherits mutant coverage for the fingerprint comparison.
