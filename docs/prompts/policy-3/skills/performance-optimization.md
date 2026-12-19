# performance-optimization

**Library source:** `claude-global-library/skills/performance-optimization/SKILL.md` (545 lines)
**Status:** active

---

## 1. Mandate for this task

Measure before optimising. The two measured hot spots are the per-character protected-span scan and the duplicate tree walks.

## 2. Concrete actions

- Replace the linear scan in `_is_in_protected_span` (`preflight_recovery.py:145-156,181`) with sorted spans plus `bisect`.
- Make `scan_bytes` decode once per file, not once per rule.
- Add no caching to the fixer in this change; that is P1.
- Keep `iter_project_py_files` a generator — converting to a list defeats the cap.

## 3. Constraints

Registry IDs: S067, S068, S069, S070, S071, S072, S073, S074

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

No new test exceeds 1 s; the 500-file synthetic scan completes under the 10-second budget.

## 5. Bearing on deferred work

P1 owns C3-C8: file-list cache, per-file violation cap, dedupe, cap-before-resolve.
