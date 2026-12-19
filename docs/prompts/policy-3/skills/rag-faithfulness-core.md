# rag-faithfulness-core

**Library source:** `claude-global-library/skills/rag-faithfulness-core/SKILL.md` (692 lines)
**Used by:** context-faithfulness-engineer
**Status:** active

---

## 1. Mandate for this task

Treat the elevated policy as a retrieval-augmented artifact whose retrieved context is this repository. Every normative sentence must be entailed by a real path:line.

## 2. Concrete actions

- Require `Evidence: path:line` and `Verified-by: tests/...::...` on every numbered requirement.
- Resolve the known drift: `README.md:188` and `:510` both describe the policy as stripping emoji/zero-width from CLI commands; `state_definition.py:62` says `OK/BLOCKED/SKIPPED` while actual values are `OK`/`FAILED`.
- Do not let a requirement ship with no resolvable evidence line.
- Report Faithfulness Excess as intended minus generic-sounding claims; a negative value means the policy asserts behaviour the repo lacks.

## 3. Constraints

Registry IDs: S258, S259, S260, S261, S262, S263, S264

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

Every policy requirement resolves to a real line containing the claimed behaviour.

## 5. Bearing on deferred work

Nothing deferred; this gate applies to the policy text itself in P4.
