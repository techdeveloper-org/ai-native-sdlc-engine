# python-core

**Library source:** `claude-global-library/skills/python-core/SKILL.md` (578 lines)
**Status:** active

---

## 1. Mandate for this task

The new modules must be idiomatic Python 3.10+ with complete type hints, frozen or slots dataclasses for value objects, and generators for traversal.

## 2. Concrete actions

- No mutable default arguments; the cap default is a module constant.
- No bare `except:`; no `os.path` where `pathlib` is available; no `print()` for diagnostics in library code.
- `scan_utils.iter_project_py_files` returns `Iterator[Path]`.
- No mutable class-level state in `console_bootstrap`; use a module-level sentinel.

## 3. Constraints

Registry IDs: S091, S092, S093, S094, S095, S096, S097, S098, S099

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

`python -c "from sdlc_engine.security.scan_utils import iter_project_py_files, VENDOR_DIR_NAMES, DEFAULT_SCAN_CAP; assert DEFAULT_SCAN_CAP == 500"` exits 0.

## 5. Bearing on deferred work

R2 inherits the anti-pattern list when narrowing handlers.
