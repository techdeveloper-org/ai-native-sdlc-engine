# multi-agent-cycle-safety-deadlock-core

**Library source:** `claude-global-library/skills/multi-agent-cycle-safety-deadlock-core/SKILL.md` (155 lines)
**Status:** advisory

---

## 1. Mandate for this task

Distinguish livelock from deadlock for the retry loop.

## 2. Concrete actions

- The loop cannot deadlock: no node waits on another.
- It can livelock in the sense of re-running an unchanged failure, which is L1's concern.
- The iteration bound is the current safety net.
- Add no progress monitor in this change.

## 3. Constraints

Registry IDs: S448, S449, S450, S451, S452

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

The livelock-versus-deadlock classification is recorded.

## 5. Bearing on deferred work

**L1 owns the no-progress monitor.**
