# api-design-core

**Library source:** `claude-global-library/skills/api-design-core/SKILL.md` (907 lines)
**Status:** active

---

## 1. Mandate for this task

`FlowState` is the interface between nodes. The Policy #3 elevation is an additive, versioned contract change: new fields only, no renames, identical table shape to Policy #2 section 5.

## 2. Concrete actions

- Model Policy #3 section 5 on `policies/encoding-validation-policy.md:118-134`.
- `unicode_check` stays `bool` with unchanged meaning; add an explicit backward-compatibility statement.
- Add the same keys to `routing/state_definition.py` beside the existing Level 0 block and to `routing/step_keys.py`.
- Error format matches `encoding_scan.py:577-578`: `<relative_path>: <violation> at line L, column C`.

## 3. Constraints

Registry IDs: S023, S024, S025, S026, S027, S028, S029, S030, S031

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

`grep -n "unicode_lossy_substitutions" policies/unicode-fix-policy.md sdlc_engine/routing/state_definition.py` returns matches in both files.

## 5. Bearing on deferred work

Nothing deferred.
