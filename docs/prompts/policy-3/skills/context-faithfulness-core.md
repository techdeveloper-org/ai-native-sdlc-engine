# context-faithfulness-core

**Library source:** `claude-global-library/skills/context-faithfulness-core/SKILL.md` (580 lines)
**Used by:** context-faithfulness-engineer
**Status:** active

---

## 1. Mandate for this task

Enforce policy-to-code direction only. Never derive a policy statement from a code path this change deletes or rewrites.

## 2. Concrete actions

- For each claim, generate a check and answer it against the codebase.
- Resolve the three ambiguities identically across architect, implementer and test author: `unicode_check` type, whether `errors="replace"` satisfies the UTF-8 criterion, and the retry ceiling.
- State the retry bound once in the policy and make `preflight_merge.py:25` and the duplicated literal in `preflight_guard_routes.py` agree with it.
- Report the minimum claim, not the mean — one fabricated line number fails the document.

## 3. Constraints

Registry IDs: S265, S266, S267, S268, S269, S270

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

No policy sentence is derived from a construct this change removes.

## 5. Bearing on deferred work

F1-F5 gates in the master file are the mechanical form of this skill.
