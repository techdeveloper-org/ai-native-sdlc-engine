# threat-modeling-core

**Library source:** `claude-global-library/skills/threat-modeling-core/SKILL.md` (492 lines)
**Used by:** security-lead-auditor
**Status:** active

---

## 1. Mandate for this task

Produce the DFD trust boundary and STRIDE enumeration, then derive the minimal cut set. Do not score with DREAD as a cardinal value.

## 2. Concrete actions

- Draw the boundary as `FlowState` → `fix_preflight_guard_issues` → filesystem; state fields are treated as trusted today (`preflight_recovery.py:586`, `:615`, `:908`).
- STRIDE: Tampering on the data store, Elevation of privilege via write outside root, Repudiation via absent audit.
- Attack tree root "overwrite a file outside project root"; leaves are absolute path in state, `..` traversal joined at `:634`, and UNC treated as absolute at `:913`. All three pass through the same join, so one containment check is the minimal cut set.
- Note the fallback at `:916-917` is already contained via `_iter_project_py_files`; only the state-list branch is unsafe.

## 3. Constraints

Registry IDs: S228, S229, S230, S231, S232, S233

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

A test asserts L1/L2/L3 each produce a rejection, and that the fallback path still processes files normally.

## 5. Bearing on deferred work

SEC1 (bidi narrowing) inherits the trust-boundary framing: content inside string tokens is also untrusted.
