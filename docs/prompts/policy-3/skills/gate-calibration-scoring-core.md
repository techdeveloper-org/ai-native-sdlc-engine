# gate-calibration-scoring-core

**Library source:** `claude-global-library/skills/gate-calibration-scoring-core/SKILL.md` (429 lines)
**Status:** advisory

---

## 1. Mandate for this task

The merge node is a STOP gate making an unaudited go/no-go decision, including an unmeasured auto-approve path.

## 2. Concrete actions

- Record that force-continue is effectively unconditional auto-approve with an unmeasured harm rate.
- Specify a log-only record per merge pass: gate id, coverage, fixable ratio, decision.
- Thresholds are provisional and the human catch-rate is unmeasured, so acting on a score is forbidden.
- A gate whose decision is irreversible must never be auto-resolved.

## 3. Constraints

Registry IDs: S380, S381, S382, S383, S384, S385, S386, S387, S388, S389, S390, S391

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

The shadow record shape is specified with all four components.

## 5. Bearing on deferred work

**L1 and L2 own emission.**
