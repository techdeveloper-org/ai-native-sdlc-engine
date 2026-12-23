# uncertainty-quantification-core

**Library source:** `claude-global-library/skills/uncertainty-quantification-core/SKILL.md` (362 lines)
**Used by:** hallucination-detector, reliability-auditor
**Status:** active

---

## 1. Mandate for this task

Distinguish measured from estimated claims in every report. Do not present a heuristic as a measurement.

## 2. Concrete actions

- Mark measured values (line numbers, counts, test outcomes) and estimates (performance, risk scores) differently.
- Do not quote a point ALE or a point CVSS without labelling it calibration-free.
- Where a claim depends on an unread file, write UNVERIFIED rather than guessing.
- Require a stated confidence for each acceptance claim.

## 3. Constraints

Registry IDs: S294, S295, S296, S297, S298

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

Every numeric claim in the bundle is labelled measured or estimated.

## 5. Bearing on deferred work

L1/L3 inherit this labelling requirement.
