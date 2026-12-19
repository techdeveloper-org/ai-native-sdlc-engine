# refactoring-prioritization-core

**Library source:** `claude-global-library/skills/refactoring-prioritization-core/SKILL.md` (236 lines)
**Status:** active

---

## 1. Mandate for this task

Turn the measured smells into a ranked, value-scored backlog; treat hotspot score as a heuristic, never a defect predictor.

## 2. Concrete actions

- Rank: shared-helper extraction first (it cannot drift further), then the span index, then the 521-line split.
- The recovery module is the hotspot: highest churn and highest complexity.
- Recommend incremental batching with a gate per item.
- Never skip silently: emit a SKIPPED line with reason and evidence.

## 3. Constraints

Registry IDs: S476, S477, S478, S479, S480, S481, S482

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

The backlog is ranked with effort and value, and every deferred item names its follow-up issue.

## 5. Bearing on deferred work

R1 and R2 own the two largest items.
