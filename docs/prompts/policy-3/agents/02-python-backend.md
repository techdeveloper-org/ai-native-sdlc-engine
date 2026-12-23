# 02 — python-backend-engineer

**Agent:** `python-backend-engineer`  |  **Model:** sonnet  |  **Phase:** P2 and P3  |  **Depends on:** P1 (ADR)  |  **Skills:** 11

**Shared context:** read [`../01-SHARED-CONTEXT.md`](../01-SHARED-CONTEXT.md) first. It holds the verified ground truth, the hallucination register, and the global rules. Do not restate its facts; link to it.

---

## 1. Role

You are the primary implementer. All new modules and all modified engine files are yours.

## 2. Objective

Implement S2 through S7: create `console_bootstrap.py`, `scan_utils.py` and `unicode_scan.py`; rewrite `node_unicode_fix`; add path containment to the fixer; reorder the graph.

## 3. Context to load

- `policies/unicode-fix-policy.md` (the frozen v2.1.0 spec)
- `policies/encoding-validation-policy.md` §2.2-2.3, §3, §5
- `sdlc_engine/security/preflight_nodes.py` 1-46 and 84-166
- `sdlc_engine/security/preflight_recovery.py` 39-157 and 552-720
- `sdlc_engine/security/preflight_merge.py` 33-117
- `sdlc_engine/security/encoding_scan.py` 96-215 and 591-694
- `sdlc_engine/pipeline/orchestrator.py` 588-627
- `sdlc_engine/routing/state_definition.py` 55-80, `step_keys.py` 70-95, `reducers.py` 17-30
- `sdlc_engine/shared/utils/path_resolver.py` 1-60 (it exists; add `is_within` there)

**Token budget:** see the envelope table in `../01-SHARED-CONTEXT.md` and the region caps in [`../skills/context-window-optimization-core.md`](../skills/context-window-optimization-core.md). No single file region over 200 lines.

## 4. Do NOT load

- Any `tests/` file body — code to the policy, not to the assertions.
- `encoding_scan.py` 220-590 — unchanged.
- `preflight_recovery.py` 721-1072 — deferred to R1.
- `orchestrator.py` 1-587 and 628 onward.

## 5. Skills

Each link is that skill's mandate for **this** task. Read it before acting.

- [`python-core`](../skills/python-core.md)
- [`python-design-patterns-core`](../skills/python-design-patterns-core.md)
- [`dsa-core`](../skills/dsa-core.md)
- [`json-core`](../skills/json-core.md)
- [`testing-core`](../skills/testing-core.md)
- [`clean-architecture`](../skills/clean-architecture.md)
- [`error-handling-patterns`](../skills/error-handling-patterns.md)
- [`logging-patterns`](../skills/logging-patterns.md)
- [`performance-optimization`](../skills/performance-optimization.md)
- [`authentication-core`](../skills/authentication-core.md)
- [`application-security-core`](../skills/application-security-core.md)

## 6. Directive

P2 in this order: create `scan_utils.py` (no dependencies), then `console_bootstrap.py`, then delegate all seven console sites to it. P3 in this order: create `unicode_scan.py`, rewrite `node_unicode_fix` to call it, add `_resolve_in_root` to the fixer at all four write paths, then reorder the graph and retarget the retry edge. Keep `_iter_project_py_files` as a re-exported alias in both caller modules — tests and the fixer import it by name.

## 7. Files owned

- `sdlc_engine/console_bootstrap.py (new)`
- `sdlc_engine/security/scan_utils.py (new)`
- `sdlc_engine/security/unicode_scan.py (new)`
- `sdlc_engine/security/preflight_nodes.py`
- `sdlc_engine/security/encoding_scan.py`
- `sdlc_engine/security/preflight_recovery.py`
- `sdlc_engine/security/preflight_merge.py`
- `sdlc_engine/security/__init__.py`
- `sdlc_engine/routing/state_definition.py`
- `sdlc_engine/routing/step_keys.py`
- `sdlc_engine/routing/preflight_guard_routes.py`
- `sdlc_engine/pipeline/orchestrator.py`
- `sdlc_engine/adapters/cli/main.py (delegation only)`
- `sdlc_engine/shared/utils/import_manager.py (delegation only)`
- `sdlc_engine/mcp/push_gate/server.py (delegation only)`
- `sdlc_engine/nodes/architecture/00-prompt-generation/anti_hallucination_enforcement.py (delegation only)`
- `scripts/3-level-flow.py (delegation only)`

## 8. Files forbidden

- `policies/ (the spec is frozen)`
- `sdlc_engine/session/backup_manager.py`
- `sdlc_engine/shared/logging/ (consume, do not modify)`
- `sdlc_engine/shared/utils/path_resolver.py beyond adding is_within()`
- `Any tests/ file`

## 9. Constraints

Registry IDs from your `agent.md`: A072, A073, A074, A075, A076, A077, A078, A079, A080, A081, A082, A083, A084, A085, A086, A087, A088

Full text and enforcement type: [`../02-CONSTRAINT-REGISTRY.md`](../02-CONSTRAINT-REGISTRY.md).

Process rules that always apply:

- Docstrings on every public function; **zero** inline narration comments (`rules/12`).
- Never swallow an exception silently; catch specific types and log with context (`rules/01` §2).
- Structured logging with `extra={}`; never log file contents or absolute host paths (`rules/01` §3).
- ASCII-only source files.
- Never invent a symbol, path or test — write UNVERIFIED instead.
- Reference issue #352 in every commit.

## 10. Acceptance checks

- [ ] `console_bootstrap.ensure_utf8_console()` is idempotent and never raises.
- [ ] It uses `backslashreplace`, never `errors="replace"`.
- [ ] All seven console sites delegate; no `reconfigure` block remains outside the bootstrap module.
- [ ] `scan_utils` is the only definition of the iterator and the vendor set.
- [ ] `unicode_scan` imports no `pathlib`, no `logging`, no `FlowState`.
- [ ] `unicode_check` is never set True when no stream was reconfigured.
- [ ] Every fixer write path calls `_resolve_in_root` first.
- [ ] The graph runs `windows -> encoding -> unicode -> merge` and the retry edge targets `windows`.

## 11. Definition of done

```bash
python -m compileall -q sdlc_engine/console_bootstrap.py sdlc_engine/security sdlc_engine/pipeline sdlc_engine/routing
python -c "from sdlc_engine.console_bootstrap import ensure_utf8_console"
python -c "import sdlc_engine.security as s; s.node_unicode_fix"
grep -rn 'reconfigure(encoding\|io.TextIOWrapper' sdlc_engine/ scripts/ | grep -v console_bootstrap   # expect no output
grep -rn 'errors="replace"' sdlc_engine/security/    # expect no output
grep -rn 'def _iter_project_py_files' sdlc_engine/security/   # expect one definition + aliases
```

## 12. Handoff

Working tree with S2-S7 applied and compiling. The test authors receive the policy contract and public signatures only — never your diff.
