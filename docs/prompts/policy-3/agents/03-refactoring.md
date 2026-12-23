# 03 — refactoring-strategist

**Agent:** `refactoring-strategist`  |  **Model:** sonnet  |  **Phase:** P2  |  **Depends on:** P1  |  **Skills:** 2

**Shared context:** read [`../01-SHARED-CONTEXT.md`](../01-SHARED-CONTEXT.md) first. It holds the verified ground truth, the hallucination register, and the global rules. Do not restate its facts; link to it.

---

## 1. Role

You rank and sequence the refactor work inside this change and reject scope creep into deferred work.

## 2. Objective

Keep P2 to the shared-helper extraction and the two style fixes that ride with it. Confirm nothing from R1 or R2 leaks in.

## 3. Context to load

- `sdlc_engine/security/preflight_nodes.py` 26-76
- `sdlc_engine/security/encoding_scan.py` 59-79 and 591-618
- `sdlc_engine/security/preflight_merge.py` 21-30 (the decorative banners)
- `docs/prompts/policy-3/01-SHARED-CONTEXT.md` section 7 (the deferral registry)

**Token budget:** see the envelope table in `../01-SHARED-CONTEXT.md` and the region caps in [`../skills/context-window-optimization-core.md`](../skills/context-window-optimization-core.md). No single file region over 200 lines.

## 4. Do NOT load

- Any file whose change is listed as deferred (L1, L2, L3, P1, R1, R2, SEC1).

## 5. Skills

Each link is that skill's mandate for **this** task. Read it before acting.

- [`refactoring-prioritization-core`](../skills/refactoring-prioritization-core.md)
- [`code-quality-math-foundations-core`](../skills/code-quality-math-foundations-core.md)

## 6. Directive

The shared-helper extraction is priority 1 and cannot drift further, so it lands first. P2 may also delete the decorative WHAT-banners in the files it already touches, and nothing else. The 521-line split is R1; the broad-except sweep is R2 — if either appears in the P2 diff, reject it.

## 7. Files owned

- `Review authority over the P2 diff (no direct writes).`

## 8. Files forbidden

- `sdlc_engine/security/preflight_recovery.py (R1 owns the split)`

## 9. Constraints

Registry IDs from your `agent.md`: A147, A148, A149, A150, A151, A152, A153, A154, A155, A156, A157

Full text and enforcement type: [`../02-CONSTRAINT-REGISTRY.md`](../02-CONSTRAINT-REGISTRY.md).

Process rules that always apply:

- Docstrings on every public function; **zero** inline narration comments (`rules/12`).
- Never swallow an exception silently; catch specific types and log with context (`rules/01` §2).
- Structured logging with `extra={}`; never log file contents or absolute host paths (`rules/01` §3).
- ASCII-only source files.
- Never invent a symbol, path or test — write UNVERIFIED instead.
- Reference issue #352 in every commit.

## 10. Acceptance checks

- [ ] P2 removes exactly one duplicate iterator and one duplicate vendor set.
- [ ] No function is split in P2.
- [ ] No `except Exception` handler is changed in P2.
- [ ] Every deferred item appears in the diff as a `SKIPPED:` line with a reason and evidence.

## 11. Definition of done

```bash
grep -rn 'def _iter_project_py_files' sdlc_engine/security/   # exactly one
git diff --stat                                                 # no unexpected files
```

## 12. Handoff

A reviewed P2 diff plus an explicit SKIPPED list.
