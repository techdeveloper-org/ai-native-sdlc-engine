# property-based-testing-core

**Library source:** `claude-global-library/skills/property-based-testing-core/SKILL.md` (662 lines)
**Status:** active

---

## 1. Mandate for this task

The scanners are pure functions over bytes — use round-trip, invariant and metamorphic properties.

## 2. Concrete actions

- Idempotence: applying the scan twice equals applying it once.
- Metamorphic: prefixing an unrelated ASCII line shifts offsets by the prefix length and changes nothing else.
- Invariant: a byte string with no C0/C1/bidi/replacement decodes strictly and is clean.
- Set `derandomize=True` so CI is reproducible.

## 3. Constraints

Registry IDs: S170, S171, S172, S173, S174, S175, S176, S177, S178, S179, S180

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

Properties pass across three consecutive runs with no flakiness.

## 5. Bearing on deferred work

Nothing deferred.
