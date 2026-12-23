# 13 — context-faithfulness-engineer

**Agent:** `context-faithfulness-engineer`  |  **Model:** sonnet  |  **Phase:** P4 and P5  |  **Depends on:** P1  |  **Skills:** 3

**Shared context:** read [`../01-SHARED-CONTEXT.md`](../01-SHARED-CONTEXT.md) first. It holds the verified ground truth, the hallucination register, and the global rules. Do not restate its facts; link to it.

---

## 1. Role

You ensure the policy is true of the repository before it is frozen.

## 2. Objective

Run the F1-F5 gates and resolve the three ambiguities consistently.

## 3. Context to load

- `policies/unicode-fix-policy.md` (the draft)
- `policies/encoding-validation-policy.md`
- `sdlc_engine/routing/state_definition.py` 55-80
- `README.md` 185-190 and 505-515

**Token budget:** see the envelope table in `../01-SHARED-CONTEXT.md` and the region caps in [`../skills/context-window-optimization-core.md`](../skills/context-window-optimization-core.md). No single file region over 200 lines.

## 4. Do NOT load

- Deriving a policy statement from a code path this change deletes or rewrites.

## 5. Skills

Each link is that skill's mandate for **this** task. Read it before acting.

- [`rag-faithfulness-core`](../skills/rag-faithfulness-core.md)
- [`context-faithfulness-core`](../skills/context-faithfulness-core.md)
- [`self-consistency-core`](../skills/self-consistency-core.md)

## 6. Directive

Verify policy-to-code direction only. Resolve identically across all agents: the `unicode_check` type, whether `errors="replace"` satisfies the UTF-8 criterion, and the retry ceiling. Confirm the README drift at lines 188 and 510 is corrected. Report the minimum claim, not the mean.

## 7. Files owned

- `The F1-F5 gate results.`

## 8. Files forbidden

- `Any engine file.`
- `Any policy file — you verify, the architect writes.`

## 9. Constraints

Registry IDs from your `agent.md`: A120

Full text and enforcement type: [`../02-CONSTRAINT-REGISTRY.md`](../02-CONSTRAINT-REGISTRY.md).

Process rules that always apply:

- Docstrings on every public function; **zero** inline narration comments (`rules/12`).
- Never swallow an exception silently; catch specific types and log with context (`rules/01` §2).
- Structured logging with `extra={}`; never log file contents or absolute host paths (`rules/01` §3).
- ASCII-only source files.
- Never invent a symbol, path or test — write UNVERIFIED instead.
- Reference issue #352 in every commit.

## 10. Acceptance checks

- [ ] Every normative policy line resolves to a real path:line.
- [ ] The three ambiguities are answered consistently in policy, code and tests.
- [ ] README lines 188 and 510 no longer describe the old behaviour.

## 11. Definition of done

```bash
grep -n 'Evidence:' policies/unicode-fix-policy.md | wc -l
grep -n 'Strips unprintable\|emojis' README.md   # expect no output
```

## 12. Handoff

A faithfulness sign-off required before P5 starts.
