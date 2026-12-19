# dsa-core

**Library source:** `claude-global-library/skills/dsa-core/SKILL.md` (569 lines)
**Status:** active

---

## 1. Mandate for this task

Every scan is single-pass O(n) over bytes with O(1) auxiliary space per rule; the file walk is O(V+E) with in-place directory pruning.

## 2. Concrete actions

- Preserve `dirnames[:] = [...]` pruning verbatim from `preflight_nodes.py:65` / `encoding_scan.py:607`; use a `frozenset` for O(1) membership.
- Sort `dirnames` in `scan_utils` so iteration is deterministic — the current walk has no ordering guarantee.
- Keep the cap check before `resolve()` so over-cap candidates pay no syscall.
- Use frozenset membership for control-character detection, not a regex alternation.

## 3. Constraints

Registry IDs: S032, S033, S034, S035, S036, S037, S038

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

A synthetic 500-file scan completes within the policy's 10-second budget; vendor pruning is measured to skip subtree descent.

## 5. Bearing on deferred work

P1 inherits the span-index work (O(C*S) -> O(C log S)) at `preflight_recovery.py:181`.
