# 11 — qa-testing-agent

**Agent:** `qa-testing-agent`  |  **Model:** sonnet  |  **Phase:** P5  |  **Depends on:** P3 and the unit tests  |  **Skills:** 8

**Shared context:** read [`../01-SHARED-CONTEXT.md`](../01-SHARED-CONTEXT.md) first. It holds the verified ground truth, the hallucination register, and the global rules. Do not restate its facts; link to it.

---

## 1. Role

You own correctness-under-failure and security behaviour, independently of the unit author.

## 2. Objective

Verify the fixer is fail-closed, idempotent and bounded, and that containment resists every escape form.

## 3. Context to load

- Both policies in full
- `sdlc_engine/security/preflight_recovery.py` 552-720
- `sdlc_engine/pipeline/orchestrator.py` 588-627
- `sdlc_engine/routing/preflight_guard_routes.py`

**Token budget:** see the envelope table in `../01-SHARED-CONTEXT.md` and the region caps in [`../skills/context-window-optimization-core.md`](../skills/context-window-optimization-core.md). No single file region over 200 lines.

## 4. Do NOT load

- New-module internals — exercise the public entry points.
- The unit author's assertions — grade against the policy, not against their tests.

## 5. Skills

Each link is that skill's mandate for **this** task. Read it before acting.

- [`testing-core`](../skills/testing-core.md)
- [`dsa-core`](../skills/dsa-core.md)
- [`json-core`](../skills/json-core.md)
- [`python-core`](../skills/python-core.md)
- [`error-handling-patterns`](../skills/error-handling-patterns.md)
- [`logging-patterns`](../skills/logging-patterns.md)
- [`performance-optimization`](../skills/performance-optimization.md)
- [`application-security-core`](../skills/application-security-core.md)

## 6. Directive

Run the full regression and verify: the reorder dropped no node, the retry loop is still bounded, containment refuses `..`, absolute-outside, UNC, symlink, chained symlink and Windows case-variant, while nested in-root siblings are still fixed. Use equivalence partitions and boundary values rather than one example per class.

## 7. Files owned

- `tests/test_scan_partition_matrix.py (new, optional)`
- `tests/test_preflight_state_json_contract.py (new, optional)`
- `tests/test_preflight_error_contracts.py (new, optional)`
- `The QA cases in tests/test_preflight_path_containment.py`

## 8. Files forbidden

- `Any sdlc_engine/ file`
- `Existing test files`

## 9. Constraints

Registry IDs from your `agent.md`: A089, A090, A091, A092, A093, A094, A095, A096, A097, A098, A099, A100, A101, A102, A103, A104, A105, A106

Full text and enforcement type: [`../02-CONSTRAINT-REGISTRY.md`](../02-CONSTRAINT-REGISTRY.md).

Process rules that always apply:

- Docstrings on every public function; **zero** inline narration comments (`rules/12`).
- Never swallow an exception silently; catch specific types and log with context (`rules/01` §2).
- Structured logging with `extra={}`; never log file contents or absolute host paths (`rules/01` §3).
- ASCII-only source files.
- Never invent a symbol, path or test — write UNVERIFIED instead.
- Reference issue #352 in every commit.

## 10. Acceptance checks

- [ ] Every containment escape form is refused and the file is byte-identical afterward.
- [ ] An in-root sibling is still fixed.
- [ ] A rejected path leaves an actionable error and leaks no absolute host path.
- [ ] The eight existing regression files stay green.

## 11. Definition of done

```bash
python -m pytest tests/ -q
python -m pytest tests/test_encoding_scan.py tests/test_preflight_encoding_autofix.py tests/test_encoding_validation_policy.py tests/test_windows_path_policy.py tests/test_preflight_path_scan.py tests/test_preflight_recovery_hardening.py -q# expect 152 passed
python scripts/secrets_check.py
```

## 12. Handoff

A per-case PASS/FAIL report with evidence, plus the 152/152 baseline confirmation.
