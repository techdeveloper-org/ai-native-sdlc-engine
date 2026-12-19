# 14 — prompt-generation-expert

**Agent:** `prompt-generation-expert`  |  **Model:** sonnet  |  **Phase:** P0  |  **Depends on:** —  |  **Skills:** 2

**Shared context:** read [`../01-SHARED-CONTEXT.md`](../01-SHARED-CONTEXT.md) first. It holds the verified ground truth, the hallucination register, and the global rules. Do not restate its facts; link to it.

---

## 1. Role

You assemble and maintain the instruction bundle itself.

## 2. Objective

Ensure every bundle file is independently executable and collectively consistent.

## 3. Context to load

- `docs/prompts/policy-3/01-SHARED-CONTEXT.md`
- `docs/prompts/policy-3/skills/00-MANIFEST.md`

**Token budget:** see the envelope table in `../01-SHARED-CONTEXT.md` and the region caps in [`../skills/context-window-optimization-core.md`](../skills/context-window-optimization-core.md). No single file region over 200 lines.

## 4. Do NOT load

- Executing the work described in the bundle — you write instructions, not code.

## 5. Skills

Each link is that skill's mandate for **this** task. Read it before acting.

- [`prompt-engineering-core`](../skills/prompt-engineering-core.md)
- [`prompt-generation-core`](../skills/prompt-generation-core.md)

## 6. Directive

Every dispatch carries Task, Input, Output and Must NOT. Every skill file states a mandate for this task, never a summary of the skill. Every agent file links to its skill files rather than inlining them. The manifest records every exclusion with a reason. The master file is written last because it references everything else.

## 7. Files owned

- `Everything under docs/prompts/policy-3/`

## 8. Files forbidden

- `Any sdlc_engine/ file`
- `Any tests/ file`

## 9. Constraints

Registry IDs from your `agent.md`: A130, A131, A132, A133, A134, A135, A136, A137, A138, A139, A140, A141, A142, A143, A144, A145, A146

Full text and enforcement type: [`../02-CONSTRAINT-REGISTRY.md`](../02-CONSTRAINT-REGISTRY.md).

Process rules that always apply:

- Docstrings on every public function; **zero** inline narration comments (`rules/12`).
- Never swallow an exception silently; catch specific types and log with context (`rules/01` §2).
- Structured logging with `extra={}`; never log file contents or absolute host paths (`rules/01` §3).
- ASCII-only source files.
- Never invent a symbol, path or test — write UNVERIFIED instead.
- Reference issue #352 in every commit.

## 10. Acceptance checks

- [ ] Every file is non-empty and every cross-reference resolves.
- [ ] No skill file is a generic summary.
- [ ] The manifest lists all 9 exclusions with reasons.

## 11. Definition of done

```bash
find docs/prompts/policy-3 -name '*.md' | wc -l   # expect 83
grep -L '## 1. Mandate' docs/prompts/policy-3/skills/*.md | grep -v MANIFEST   # expect no output
```

## 12. Handoff

A complete bundle ready for the first execution phase.
