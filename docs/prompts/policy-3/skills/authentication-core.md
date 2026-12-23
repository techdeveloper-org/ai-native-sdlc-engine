# authentication-core

**Library source:** `claude-global-library/skills/authentication-core/SKILL.md` (878 lines)
**Status:** active

---

## 1. Mandate for this task

There is no identity flow here, so the mandate is the authorisation analogue: object-level authorisation on every write target.

## 2. Concrete actions

- Capture the root once at fixer entry: `Path(state["project_root"]).resolve()`.
- Deny by default: writable only if the resolved target is under root and no component is a reparse point.
- Do not treat `VENDOR_DIR_NAMES` as an authorisation list — it is a scan filter.
- Never write directly with `write_text`; use the existing atomic sibling plus `os.replace`.

## 3. Constraints

Registry IDs: S121, S122, S123, S124, S125, S126, S127, S128, S129, S130, S131, S132

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

A test where `project_root` is itself a symlink shows the resolved root governs, not the textual root.

## 5. Bearing on deferred work

SEC1 inherits the deny-by-default framing.
