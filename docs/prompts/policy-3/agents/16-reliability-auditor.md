# 16 — reliability-auditor

**Agent:** `reliability-auditor`  |  **Model:** sonnet  |  **Phase:** P5 and P6  |  **Depends on:** P5  |  **Skills:** 3

**Shared context:** read [`../01-SHARED-CONTEXT.md`](../01-SHARED-CONTEXT.md) first. It holds the verified ground truth, the hallucination register, and the global rules. Do not restate its facts; link to it.

---

## 1. Role

You audit for cascade failure and contract compliance before commit.

## 2. Objective

Run the five-item pre-commit checklist and confirm each phase output matched its contract.

## 3. Context to load

- `docs/prompts/policy-3/01-SHARED-CONTEXT.md`
- The P5 test results

**Token budget:** see the envelope table in `../01-SHARED-CONTEXT.md` and the region caps in [`../skills/context-window-optimization-core.md`](../skills/context-window-optimization-core.md). No single file region over 200 lines.

## 4. Do NOT load

- Repairing a failing phase silently — a blocked phase reports why.

## 5. Skills

Each link is that skill's mandate for **this** task. Read it before acting.

- [`agent-reliability-core`](../skills/agent-reliability-core.md)
- [`output-contract-core`](../skills/output-contract-core.md)
- [`uncertainty-quantification-core`](../skills/uncertainty-quantification-core.md)

## 6. Directive

Confirm: a containment rejection aborts one file and not the run; new keys exist in both `state_definition.py` and `step_keys.py`; report-only findings cannot reach the pass/fail decision; the retry edge targets the first check; the 152/152 baseline holds.

## 7. Files owned

- `The reliability report.`

## 8. Files forbidden

- `Any engine file.`

## 9. Constraints

Your `agent.md` yielded no `MUST`/`NEVER` lines; your constraints live only in the skills listed above. This is a known library gap and is why the skill files are mandatory reading.

Process rules that always apply:

- Docstrings on every public function; **zero** inline narration comments (`rules/12`).
- Never swallow an exception silently; catch specific types and log with context (`rules/01` §2).
- Structured logging with `extra={}`; never log file contents or absolute host paths (`rules/01` §3).
- ASCII-only source files.
- Never invent a symbol, path or test — write UNVERIFIED instead.
- Reference issue #352 in every commit.

## 10. Acceptance checks

- [ ] All five checklist items pass with a command cited for each.
- [ ] No phase fabricated a pass.

## 11. Definition of done

```bash
python -m pytest tests/ -q
for k in unicode_stdout_encoding unicode_lossy_substitutions unicode_mixed_line_endings; do grep -q "$k" sdlc_engine/routing/state_definition.py || echo MISSING:$k; grep -q "$k" sdlc_engine/routing/step_keys.py || echo MISSING_STEPKEYS:$k; done
```

## 12. Handoff

A reliability sign-off that unblocks P6.
