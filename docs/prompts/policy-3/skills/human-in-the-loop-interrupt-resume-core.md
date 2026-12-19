# human-in-the-loop-interrupt-resume-core

**Library source:** `claude-global-library/skills/human-in-the-loop-interrupt-resume-core/SKILL.md` (167 lines)
**Status:** advisory

---

## 1. Mandate for this task

The HITL prompt is an in-node `input()`, not `interrupt_before`.

## 2. Concrete actions

- A checkpoint before the ask node re-prompts on resume; a checkpoint after it holds the retry count stably.
- In non-interactive mode the default is auto-fix, which is a default and not consent.
- Record that no provenance of a human decision is stored today.
- Do not convert to `interrupt_before` in this change.

## 3. Constraints

Registry IDs: S464, S465, S466, S467, S468

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

The current HITL mechanism is documented accurately.

## 5. Bearing on deferred work

**L2 owns approval provenance.**
