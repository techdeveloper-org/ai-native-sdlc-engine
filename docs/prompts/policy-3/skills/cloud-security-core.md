# cloud-security-core

**Library source:** `claude-global-library/skills/cloud-security-core/SKILL.md` (875 lines)
**Status:** active

---

## 1. Mandate for this task

Path containment is a preventive control under deny-by-default, not a detective log.

## 2. Concrete actions

- Apply containment after resolution, covering symlinks and `..`, before `backup_file` / `_atomic_write_*` in all four repair loops.
- An absolute path in a state list is accepted only if `is_within(project_root, path)`.
- Log denied attempts at ERROR severity carrying candidate and root, preserving evidence without writing.
- Do not add re-verification inside `_atomic_write_*` in this change; keep the guard at the call site where the target is chosen.

## 3. Constraints

Registry IDs: S083, S084, S085, S086, S087, S088, S089, S090

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

A state target of `../outside.py` produces a `fix_errors` entry and the file is left untouched.

## 5. Bearing on deferred work

L3 inherits the audit requirement for denied attempts.
