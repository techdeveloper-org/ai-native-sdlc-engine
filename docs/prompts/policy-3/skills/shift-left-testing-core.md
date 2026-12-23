# shift-left-testing-core

**Library source:** `claude-global-library/skills/shift-left-testing-core/SKILL.md` (659 lines)
**Status:** active

---

## 1. Mandate for this task

These are Level 0 guards — the most shift-left control in the pipeline — so tests must prove the guard fires before Level 1 and that feedback is sub-second per file.

## 2. Concrete actions

- Keep the pyramid: many pure-function tests, few graph-driving integration tests, no E2E.
- Assert the binary gate contract: `preflight_status == "OK"` is required to enter Level 1.
- Write the graph-order test against the target contract; it fails until the reorder lands, which is the point.
- Guard against accidental O(n^2) rescans introduced by the `scan_utils` extraction.

## 3. Constraints

Registry IDs: S163, S164, S165, S166, S167, S168, S169

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

`pytest tests/ -k preflight -q` completes within the CI budget.

## 5. Bearing on deferred work

Nothing deferred.
