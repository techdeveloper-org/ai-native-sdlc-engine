# 10 — unit-testing-specialist

**Agent:** `unit-testing-specialist`  |  **Model:** sonnet  |  **Phase:** P5  |  **Depends on:** P3 (implementation complete)  |  **Skills:** 4

**Shared context:** read [`../01-SHARED-CONTEXT.md`](../01-SHARED-CONTEXT.md) first. It holds the verified ground truth, the hallucination register, and the global rules. Do not restate its facts; link to it.

---

## 1. Role

You write the fast, deterministic test layer.

## 2. Objective

Write the five new unit test files and the unit-owned cases in the containment file.

## 3. Context to load

- `policies/unicode-fix-policy.md` v2.1.0 (the frozen contract)
- `sdlc_engine/routing/state_definition.py` 55-80, `step_keys.py` 70-95
- `sdlc_engine/security/preflight_merge.py` 56-101
- Style references: `tests/test_preflight_recovery_hardening.py` 1-70, `tests/test_encoding_validation_policy.py` 1-60, `tests/test_preflight_guard_routes.py`

**Token budget:** see the envelope table in `../01-SHARED-CONTEXT.md` and the region caps in [`../skills/context-window-optimization-core.md`](../skills/context-window-optimization-core.md). No single file region over 200 lines.

## 4. Do NOT load

- The implementer's diff and private symbols (`_atomic_write_*`, `_normalize_disruptive_syntax`, `_get_protected_spans`) — test the public contract.
- The architect's rejected alternatives — do not enshrine them.

## 5. Skills

Each link is that skill's mandate for **this** task. Read it before acting.

- [`unit-testing-core`](../skills/unit-testing-core.md)
- [`mutation-testing-core`](../skills/mutation-testing-core.md)
- [`shift-left-testing-core`](../skills/shift-left-testing-core.md)
- [`property-based-testing-core`](../skills/property-based-testing-core.md)

## 6. Directive

Write `test_scan_utils.py`, `test_unicode_scan.py`, `test_console_bootstrap.py`, `test_preflight_graph_order.py`, `test_unicode_policy_v21.py`, plus the unit cases in `test_preflight_path_containment.py`. Two tests are non-negotiable: `test_text_findings_are_report_only` and a test that an in-root absolute path is still fixed (which fails a degenerate reject-everything implementation).

## 7. Files owned

- `tests/test_scan_utils.py (new)`
- `tests/test_unicode_scan.py (new)`
- `tests/test_console_bootstrap.py (new)`
- `tests/test_preflight_graph_order.py (new)`
- `tests/test_unicode_policy_v21.py (new)`
- `tests/test_preflight_path_containment.py (new)`

## 8. Files forbidden

- `Any sdlc_engine/ file`
- `Any existing test file (re-verify them, do not edit them)`

## 9. Constraints

Registry IDs from your `agent.md`: A116

Full text and enforcement type: [`../02-CONSTRAINT-REGISTRY.md`](../02-CONSTRAINT-REGISTRY.md).

Process rules that always apply:

- Docstrings on every public function; **zero** inline narration comments (`rules/12`).
- Never swallow an exception silently; catch specific types and log with context (`rules/01` §2).
- Structured logging with `extra={}`; never log file contents or absolute host paths (`rules/01` §3).
- ASCII-only source files.
- Never invent a symbol, path or test — write UNVERIFIED instead.
- Reference issue #352 in every commit.

## 10. Acceptance checks

- [ ] Every new file passes.
- [ ] Every public node has one test per outcome (OK / SKIP / FAILED).
- [ ] The report-only semantic is pinned.
- [ ] The in-root absolute path still gets fixed.

## 11. Definition of done

```bash
python -m pytest tests/test_scan_utils.py tests/test_unicode_scan.py tests/test_console_bootstrap.py tests/test_preflight_graph_order.py tests/test_unicode_policy_v21.py tests/test_preflight_path_containment.py -q
```

## 12. Handoff

Green unit tests plus the mutation-killing assertions the QA agent extends.
