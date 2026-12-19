# json-core

**Library source:** `claude-global-library/skills/json-core/SKILL.md` (426 lines)
**Status:** active

---

## 1. Mandate for this task

The audit record is a JSON artifact and must obey RFC 8259; reuse the existing writer rather than inventing a second format.

## 2. Concrete actions

- Register the operation before calling: `AUDITABLE_OPERATIONS` at `security/audit_logger.py:22-30` is an allowlist and unknown ops are dropped at `:124`.
- Audit metadata per write: relative posix path, category, bytes before/after, sha256 before/after, outcome.
- Do not put file content, absolute host paths, or the session secret in metadata.
- Digest payloads use `sort_keys=True` and `ensure_ascii=True`.

## 3. Constraints

Registry IDs: S106, S107, S108, S109, S110, S111, S112, S113

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

After a forced fix, the audit log gains exactly one valid JSON line per modified file and `json.loads` succeeds on every line.

## 5. Bearing on deferred work

L3 owns the hash chain and retention fields.
