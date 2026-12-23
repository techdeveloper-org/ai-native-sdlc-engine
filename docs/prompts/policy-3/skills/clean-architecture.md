# clean-architecture

**Library source:** `claude-global-library/skills/clean-architecture/SKILL.md` (444 lines)
**Status:** active

---

## 1. Mandate for this task

Extract the duplicated traversal into one adapter, and give path containment a home rather than inventing a third location.

## 2. Concrete actions

- Create `sdlc_engine/security/scan_utils.py` holding `VENDOR_DIR_NAMES` and `iter_project_py_files`; delete the copies at `preflight_nodes.py:26,49` and `encoding_scan.py:59,591`.
- Add `is_within(root, candidate)` to `shared/utils/path_resolver.py` and use it in the fixer before every write.
- `unicode_scan.py` is the inner layer: it takes bytes and imports no `Path`, no logging, no `FlowState`.
- Move the function-local private import at `preflight_recovery.py:902` to module scope from `scan_utils`.

## 3. Constraints

Registry IDs: S008, S009, S010, S011, S012, S013, S014

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

`grep -rn "def _iter_project_py_files" sdlc_engine/security/` returns one definition plus aliases; `unicode_scan.py` imports neither `pathlib` nor `logging`.

## 5. Bearing on deferred work

R1 (fixer split) inherits the layering.
