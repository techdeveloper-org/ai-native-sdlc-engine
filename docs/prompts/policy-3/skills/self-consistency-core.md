# self-consistency-core

**Library source:** `claude-global-library/skills/self-consistency-core/SKILL.md` (379 lines)
**Used by:** context-faithfulness-engineer
**Status:** active

---

## 1. Mandate for this task

Run k=3 independent readings of the ambiguous clauses before freezing the policy. A cluster below 0.6 is a signal to re-read, not to vote.

## 2. Concrete actions

- Ambiguity 1: `unicode_check` is `bool` (`preflight_nodes.py:107,113,137,154`) while the stub policy says `"PASS"`/`"FAIL"` (`unicode-fix-policy.md:54-56`) and merge reads truthiness (`preflight_merge.py:56`).
- Ambiguity 2: `errors="replace"` currently satisfies the console criterion but the file-level rule forbids replacement.
- Ambiguity 3: the retry ceiling is stated differently in merge, routes, and the ask node.
- Freeze only when all three are answered identically by architect, implementer and test author.

## 3. Constraints

Registry IDs: S271, S272, S273, S274

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

A recorded resolution exists for all three ambiguities before P4 starts.

## 5. Bearing on deferred work

L1 (loop correctness) cannot start until ambiguity 3 is resolved here.
