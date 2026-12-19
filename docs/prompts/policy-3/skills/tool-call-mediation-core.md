# tool-call-mediation-core

**Library source:** `claude-global-library/skills/tool-call-mediation-core/SKILL.md` (286 lines)
**Status:** advisory

---

## 1. Mandate for this task

The three checks are mediated tools; merge is result injection and the ask node is the HITL gate.

## 2. Concrete actions

- A denied approval must be injected as an observation, not silently dropped.
- Errors must be tagged retryable versus permanent.
- The non-interactive default must record that it was a default, not a human approval.
- Never retry a permanent class.

## 3. Constraints

Registry IDs: S346, S347, S348, S349, S350, S351, S352, S353

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

The retryable/permanent split is recorded against real class names.

## 5. Bearing on deferred work

**L1 and L2 own the implementation.**
