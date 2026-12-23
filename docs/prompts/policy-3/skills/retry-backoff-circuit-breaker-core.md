# retry-backoff-circuit-breaker-core

**Library source:** `claude-global-library/skills/retry-backoff-circuit-breaker-core/SKILL.md` (497 lines)
**Status:** advisory

---

## 1. Mandate for this task

Distinguish retry from breaker. No backoff is warranted for local deterministic file rewrites; a per-class breaker is.

## 2. Concrete actions

- State explicitly that jittered backoff is out of scope because there is no shared contention.
- Define the breaker per violation class, opening after the first unfixable sighting.
- Report the retry-cap justification in terms of per-attempt success probability.
- Do not invent a fleet-level breaker for a single process.

## 3. Constraints

Registry IDs: S363, S364, S365, S366, S367, S368, S369, S370

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

The breaker state machine is recorded with its transition triggers.

## 5. Bearing on deferred work

**L1 owns the breaker.**
