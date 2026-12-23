# prompt-engineering-core

**Library source:** `claude-global-library/skills/prompt-engineering-core/SKILL.md` (725 lines)
**Used by:** orchestrator-agent, prompt-generation-expert
**Status:** active

---

## 1. Mandate for this task

Make every dispatch unambiguous, line-bounded and machine-verifiable.

## 2. Concrete actions

- Every dispatch carries four fields: Task (one verb), Input (exact paths + line ranges), Output (unified diff or "no change"), Must NOT (out-of-scope files, no new narration comments).
- Restate the no-narration-comment rule last, to counter position bias.
- Pass line ranges, never whole files.
- Include two diff-shaped examples so the expected output shape is unambiguous.

## 3. Constraints

Registry IDs: S275, S276, S277, S278, S279, S280

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

Any dispatch missing a field or a line range is rejected before it runs.

## 5. Bearing on deferred work

R1/R2 dispatches reuse this contract.
