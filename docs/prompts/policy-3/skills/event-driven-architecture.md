# event-driven-architecture

**Library source:** `claude-global-library/skills/event-driven-architecture/SKILL.md` (731 lines)
**Status:** active

---

## 1. Mandate for this task

Treat the retry loop as a redelivery loop: consumers must be idempotent per attempt and non-repairable inputs must be classified as poison rather than redelivered.

## 2. Concrete actions

- Reuse `preflight_retry_count` as the attempt counter; do not add a parallel counter.
- Classify repairable (BOM, disruptive, windows path) versus non-repairable (non-UTF-8, null bytes) at `preflight_recovery.py:820-845`.
- Keep the existing idempotent short-circuits at `:643-644` and `:736-738` and document them.
- Do not add an event bus or broker; LangGraph edges are not a message queue.

## 3. Constraints

Registry IDs: S015, S016, S017, S018, S019, S020, S021, S022

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

A rejection records which class it belongs to, so retry policy can differ per class later.

## 5. Bearing on deferred work

L1 owns poison classification and the per-class breaker.
