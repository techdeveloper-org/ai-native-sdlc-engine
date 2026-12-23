# india-cyber-regulatory-core

**Library source:** `claude-global-library/skills/india-cyber-regulatory-core/SKILL.md` (1389 lines)
**Used by:** security-lead-auditor
**Status:** active

---

## 1. Mandate for this task

Apply CERT-In Directions 2022, DPDP Act 2023, and BSA 2023 s.63 precisely — do not inflate. State what is reportable and what is not, with section numbers.

## 2. Concrete actions

- State that an out-of-root overwrite is not by itself a CERT-In Annexure I category; it becomes reportable only if it results in unauthorised access or compromise.
- State that DPDP s.8(5) exposure is conditional on whether a mutated file contains personal data, and that no data-classification inventory exists for the mutation targets.
- Record the evidentiary gap: `audit_logger.py:89-96` uses `TimedRotatingFileHandler` with plain `%(message)s`, no hash chain, so s.63(2)/(4) conditions cannot be met.
- Do not claim a 180-day CERT-In retention when `:92` keeps 30 daily files.

## 3. Constraints

Registry IDs: S213, S214, S215, S216, S217, S218, S219, S220, S221, S222, S223, S224, S225, S226, S227

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

The policy text contains no regulatory claim without a section number and a stated precondition.

## 5. Bearing on deferred work

L3 owns retention as a named parameter and the hash chain needed for a s.63 certificate.
