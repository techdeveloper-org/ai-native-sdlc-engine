# cyber-risk-quantification-core

**Library source:** `claude-global-library/skills/cyber-risk-quantification-core/SKILL.md` (1600 lines)
**Used by:** security-lead-auditor
**Status:** active

---

## 1. Mandate for this task

Quantify the inherent loss exposure of the fixer write path rather than accepting "contained" as a binary claim. Decompose through FAIR, then compute residual risk after the containment control. A control that is not on the write path scores effectiveness zero.

## 2. Concrete actions

- Model TEF as elevated by unattended execution: `windows-path-policy.md` defaults to auto-fix when non-interactive, and `preflight_recovery.py:522-537` implements that.
- Score vulnerability factor ≈1 for out-of-root targets at `preflight_recovery.py:633-634`, `:721-722`, `:822`, `:913`.
- Note that `encoding_scan.py:612`'s containment has effectiveness 0 for the write path — it guards enumeration, not mutation.
- State residual risk as a product over controls (containment, backup, audit) with the independence caveat, not a single product number.
- Label any ALE figure a calibration-free estimate per the skill's own response rule; do not quote a point value.

## 3. Constraints

Registry IDs: S181, S182, S183, S184, S185, S186, S187, S188, S189, S190, S191, S192

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

A test supplies an absolute out-of-root path and a UNC path for each of the four state lists and asserts byte-identical targets plus a recorded error.

## 5. Bearing on deferred work

L3 (audit chain) inherits this skill's requirement that residual-risk evidence be retrievable per mutation.
