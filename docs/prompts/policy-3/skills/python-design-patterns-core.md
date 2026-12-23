# python-design-patterns-core

**Library source:** `claude-global-library/skills/python-design-patterns-core/SKILL.md` (1703 lines)
**Status:** active

---

## 1. Mandate for this task

Apply Strategy + Facade + Adapter, not inheritance hierarchies. Dispatch by table lookup once there are three or more categories.

## 2. Concrete actions

- `unicode_scan` composes an ordered tuple of check callables; adding a rule requires no edit to `scan_bytes`.
- `node_unicode_fix` becomes a thin facade over `console_bootstrap` and `unicode_scan`, keeping its symbol and its four `write_level_log` sites.
- `scan_utils` is an iterator, not a class hierarchy.
- Do not build an ABC for a single implementation.

## 3. Constraints

Registry IDs: S100, S101, S102, S103, S104, S105

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

`grep -n "class .*(ABC)" sdlc_engine/security/unicode_scan.py` returns no matches.

## 5. Bearing on deferred work

R1 inherits the facade boundary when the fixer is split.
