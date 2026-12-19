# security-governance-compliance

**Library source:** `claude-global-library/skills/security-governance-compliance/SKILL.md` (986 lines)
**Used by:** security-lead-auditor
**Status:** active

---

## 1. Mandate for this task

Map the change to ISO/IEC 27001:2022 Annex A and NIST SSDF, and require retrievable evidence. A control is not implemented until an auditor can pull a record of the action.

## 2. Concrete actions

- Record that `security/audit_logger.py:22-30` has no file-mutation operation and drops unknown ops at `:124` — the fixer writes at `:663`, `:756`, `:966` and never audits.
- Record that `_redact_metadata` (`:34`) matches top-level keys only, so a nested `{"ctx": {"secret": ...}}` passes through unredacted.
- Note the policy/code divergence: `windows-path-policy.md:18,57` asserts fail-closed non-destructive operations, but backup is conditional on `session_id` (`preflight_recovery.py:580`).
- Require one audit record per mutation with resolved path, sha256 before/after, and outcome.

## 3. Constraints

Registry IDs: S193, S194, S195, S196, S197, S198, S199, S200

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

Grep proves no path from a state list reaches `_atomic_write_*` without a preceding containment call, and a test captures `audit_log` asserting one record per write with both hashes.

## 5. Bearing on deferred work

L3 owns the hash chain, sequence numbers, and retention parameter that make the record BSA 2023 s.63-compliant.
