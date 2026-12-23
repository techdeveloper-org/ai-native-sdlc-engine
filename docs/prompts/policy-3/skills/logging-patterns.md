# logging-patterns

**Library source:** `claude-global-library/skills/logging-patterns/SKILL.md` (1111 lines)
**Status:** active

---

## 1. Mandate for this task

Make every touched log call structured and stop free-text logging.

## 2. Concrete actions

- Convert these sites to `extra={}`: `preflight_nodes.py:101,107,150,191,283,307`; `preflight_merge.py:54,107`; `preflight_recovery.py:387,422-429,528,531,534`.
- Emit one INFO on console-bootstrap state transition and DEBUG per file — never INFO inside a 500-file loop.
- Every record carries `session_id` and a relative POSIX path; never an absolute host path.
- Never log file contents; log only path, line, column and count.

## 3. Constraints

Registry IDs: S048, S049, S050, S051, S052, S053, S054, S055, S056, S057, S058, S059, S060, S061, S062, S063, S064, S065, S066

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

Every log call in a modified function carries `extra=`; no f-string concatenation of paths into a message.

## 5. Bearing on deferred work

L3 owns the audit channel and hash chain.
