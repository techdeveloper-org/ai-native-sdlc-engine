# unit-testing-core

**Library source:** `claude-global-library/skills/unit-testing-core/SKILL.md` (425 lines)
**Status:** active

---

## 1. Mandate for this task

One behaviour per test, `should_..._when_...` naming, real files under `tmp_path`, no mocks of code we own.

## 2. Concrete actions

- Write `test_scan_utils.py`, `test_unicode_scan.py`, `test_console_bootstrap.py`, `test_preflight_graph_order.py`, `test_unicode_policy_v21.py`.
- Include `test_text_findings_are_report_only`: a mixed-line-ending file yields an entry AND `unicode_check is True`.
- Include a test that an in-root absolute path is still fixed, so a degenerate reject-everything implementation fails.
- Key constants from `StepKeys`; avoid raw strings in assertions.

## 3. Constraints

Registry IDs: S142, S143, S144, S145, S146, S147, S148, S149, S150, S151

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

`pytest tests/test_scan_utils.py tests/test_unicode_scan.py tests/test_console_bootstrap.py tests/test_preflight_graph_order.py tests/test_unicode_policy_v21.py -q` passes.

## 5. Bearing on deferred work

L1/L2 add tests for no-progress and the halt node.
