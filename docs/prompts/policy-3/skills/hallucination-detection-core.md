# hallucination-detection-core

**Library source:** `claude-global-library/skills/hallucination-detection-core/SKILL.md` (760 lines)
**Used by:** hallucination-detector
**Status:** active

---

## 1. Mandate for this task

Detect claims that do not resolve against the repository. The known failure mode is an agent asserting a symbol or path that does not exist.

## 2. Concrete actions

- Apply the hallucination register in `01-SHARED-CONTEXT.md` section 5 verbatim; a recurrence is an automatic reject.
- For every new symbol in the diff, assert it resolves via `hasattr` or grep.
- For every cited path, confirm the file exists and the cited line contains the claimed behaviour.
- Flag any agent output that cites a test file not on disk.

## 3. Constraints

Registry IDs: S287, S288, S289, S290, S291, S292, S293

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

Zero unresolved claims survive to commit.

## 5. Bearing on deferred work

Nothing deferred; applies at P5/P6.
