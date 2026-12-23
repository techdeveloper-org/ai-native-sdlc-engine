# state-merge-reduce-semantics-core

**Library source:** `claude-global-library/skills/state-merge-reduce-semantics-core/SKILL.md` (163 lines)
**Status:** active

---

## 1. Mandate for this task

Analyse each new key under the existing reducer before declaring its type.

## 2. Concrete actions

- `_merge_lists` returns `current + update` — associative, not idempotent (`routing/reducers.py:27-28`).
- Therefore all seven new keys are declared plain, not annotated with the reducer.
- The existing `errors` field already suffers this and is worked around by returning only fresh entries (`preflight_merge.py:71-76`).
- Document that a list key annotated with the reducer would accumulate across retries.

## 3. Constraints

Registry IDs: S409, S410, S411, S412, S413, S414

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

All new keys are declared plain and the rationale is recorded.

## 5. Bearing on deferred work

L1's fingerprint must be computed from scan lists only, never from `errors`.
