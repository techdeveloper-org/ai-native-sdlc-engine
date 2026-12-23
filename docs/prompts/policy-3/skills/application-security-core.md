# application-security-core

**Library source:** `claude-global-library/skills/application-security-core/SKILL.md` (917 lines)
**Status:** active

---

## 1. Mandate for this task

Map to OWASP A01 and A04: the fixer is an automatic, under-audited writer that trusts a path from mutable graph state.

## 2. Concrete actions

- Implement containment at the three write sites: `preflight_recovery.py:663`, `:756`, `:966`.
- Replace the unsafe joins at `:633-634` and `:721-722` with one helper.
- Keep the fail-closed backup contract at `:646-660` and `:740-754`; never add a proceed-without-backup branch.
- Containment already excludes anything outside root, so no extra self-protection list is needed.

## 3. Constraints

Registry IDs: S133, S134, S135, S136, S137, S138, S139, S140, S141

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

`grep -n "_atomic_write" sdlc_engine/security/preflight_recovery.py` shows every write preceded within five lines by a containment call.

## 5. Bearing on deferred work

L3 inherits the audit requirement; SEC1 inherits token-classification.
