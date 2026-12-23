# multi-agent-context-isolation-core

**Library source:** `claude-global-library/skills/multi-agent-context-isolation-core/SKILL.md` (449 lines)
**Used by:** context-engineering-agent
**Status:** active

---

## 1. Mandate for this task

Two normative documents govern this task and disagree in scope. Namespace them so neither is cited to justify the other.

## 2. Concrete actions

- Console/stream rules come from Policy #3; file-byte rules come from Policy #2. Never apply a console rule to source-file scanning, or vice versa.
- The test-author namespace contains the policy plus public contract keys only — never private helper names (`_normalize_disruptive_syntax`, `_atomic_write_*`, `_get_protected_spans`).
- Architect design rationale reaches implementers but not the test author, so tests cannot enshrine a rejected alternative.
- QA receives file names and checklist, not other agents' test bodies.

## 3. Constraints

Registry IDs: S250, S251, S252, S253, S254, S255, S256, S257

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

A leakage check confirms no test file imports a private symbol introduced by this change.

## 5. Bearing on deferred work

R1/R2 inherit the same namespace rules when the fixer is split and handlers are narrowed.
