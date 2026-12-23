# prompt-generation-core

**Library source:** `claude-global-library/skills/prompt-generation-core/SKILL.md` (702 lines)
**Used by:** prompt-generation-expert
**Status:** active

---

## 1. Mandate for this task

Assemble the per-agent and per-skill instruction set so each file is independently executable and collectively consistent.

## 2. Concrete actions

- Each skill file states a mandate for THIS task, never a summary of the skill.
- Each agent file links to its skill files rather than inlining them, so one mandate has one home.
- The manifest records every excluded skill with its reason.
- The master file is written last because it references every other file.

## 3. Constraints

Registry IDs: S281, S282, S283, S284, S285, S286

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

Every file in the bundle is non-empty and every cross-reference resolves to an existing file.

## 5. Bearing on deferred work

Nothing deferred.
