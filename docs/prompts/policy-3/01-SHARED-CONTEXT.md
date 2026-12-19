# 01 — Shared Context

**Every file in this bundle links here instead of restating facts.** If a fact appears in an
agent or skill file and conflicts with this file, this file wins.

Verified 2026-12-19 against `ai-native-sdlc-engine` @ `01ddd54`.

---

## 1. What we are doing

Elevate `policies/unicode-fix-policy.md` from a 56-line v1.0.0 stub to v2.1.0 (six sections,
~150 lines), matching the standard already set by `policies/encoding-validation-policy.md`
(133 lines, v2.1.0). Alongside it, fix three defects found in the code that policy governs.

**Issue:** #352 · **Branch:** `feature/352-policy-3-unicode-v210`

---

## 2. The three defects

### F-1 · The fixer writes outside the project root

The scanner is contained:

```python
# encoding_scan.py:612 and preflight_nodes.py:70
if file_path.resolve().is_relative_to(resolved_root):
```

The fixer is not:

```python
# preflight_recovery.py:633-634   (siblings at :721-722, :821-822, :911-915)
target_p = Path(bom_file_str)
py_file = target_p if target_p.is_absolute() else (project_root / target_p)
```

`_safe_rel_path` (`:315`) **formats** a path; it does not gate one. An absolute or UNC path in
`encoding_bom_files` / `windows_path_violating_files` is used verbatim for backup and
`os.replace`.

**Fix (S6):** a single `_resolve_in_root(file_str, project_root) -> Optional[Path]` that is the
only constructor of a writable path in that module. Invariants I1–I3:

- **I1** — resolved target must be `is_relative_to(project_root.resolve())`
- **I2** — resolved target must be a regular file; reparse-point/symlink parents rejected
- **I3** — rejection is fail-closed **and loud**: append to `fix_errors`, never silently `continue`

### F-2 · Console bootstrap implemented 7 times with 3 policies

| File | Lines | `errors=` | Notes |
|---|---|---|---|
| `adapters/cli/main.py` | 101, 103 | `replace` | win32-gated |
| `scripts/3-level-flow.py` | 101, 103 | `replace` | win32-gated |
| `mcp/push_gate/server.py` | 341, 342 | `replace` (stdin), **none** (stdout) | only site touching stdin |
| `nodes/architecture/00-prompt-generation/anti_hallucination_enforcement.py` | 29, 30 | **none** | |
| `security/preflight_nodes.py` | 125, 128, 132, 135 | `replace` | `TextIOWrapper` fallback |
| `security/preflight_recovery.py` | 594, 596, 599, 601 | `replace` | `TextIOWrapper` fallback |
| `shared/utils/import_manager.py` | 31, 35, 38, 42 | **none** | `TextIOWrapper` fallback |

**Fix (S2):** one idempotent `ensure_utf8_console()`; all seven sites delegate.

### F-3 · Graph order contradicts policy numbering

Code: `unicode → encoding → windows` (`orchestrator.py:597-600`).
Policies: Step 1 = windows, Step 2 = encoding, Step 3 = unicode.

**Fix (S7):** reorder to `windows → encoding → unicode → merge`; retry edge
(`orchestrator.py:627`) retargeted from `preflight_guard_unicode` to `preflight_guard_windows`.

---

## 3. Why the reorder is safe

`unicode` is what makes stdout UTF-8-safe. `windows` logs file paths — the least controllable
Unicode in the system. Running `windows` first would log before that safety exists.

**Verified mitigations:**

- There is **no** `print` or `sys.stdout.write` in `preflight_nodes.py` or `preflight_merge.py`.
- Direct console writes exist only at `preflight_recovery.py:431,434,524`, inside
  `ask_preflight_guard_fix`, which runs *after* the unicode node.
- Residual risk is limited to `error_logger.py:341` (fires only when a log-file write fails) and
  logging's default stream handler.

**Resolution:** the console bootstrap runs at *process entry* and at *node heads*, and is
idempotent. Ordering therefore cannot affect safety, and Policy #3 splits cleanly into
console/stream state (order-independent) and text-shape auditing (a node).

---

## 4. Verified ground truth

Every line number below was read directly from the tree. **Do not restate these elsewhere —
link here.**

| Fact | Location |
|---|---|
| `node_unicode_fix(state) -> dict` | `security/preflight_nodes.py:84` |
| `node_encoding_validation` | `security/preflight_nodes.py:169` |
| `node_windows_path_check` | `security/preflight_nodes.py:253` |
| Non-Windows early return (SKIP, sets `True`) | `security/preflight_nodes.py:113-120` |
| `errors="replace"` console reconfigure | `security/preflight_nodes.py:125,128,132,135` |
| `unicode_check` assigned `True` | `security/preflight_nodes.py:107, 113, 137` |
| `unicode_check` assigned `False` | `security/preflight_nodes.py:154` |
| **`unicode_check` is set `True` unconditionally on success path — even when nothing was applied** | `security/preflight_nodes.py:137` |
| `_iter_project_py_files` (duplicate #1) | `security/preflight_nodes.py:49` |
| `_VENDOR_DIR_NAMES` (duplicate #1) | `security/preflight_nodes.py:26` |
| `_iter_project_py_files` (duplicate #2) | `security/encoding_scan.py:591` |
| `_VENDOR_DIR_NAMES` (duplicate #2) | `security/encoding_scan.py:59` |
| Scanner containment | `security/encoding_scan.py:612`, `security/preflight_nodes.py:70` |
| **Fixer: no containment** | `security/preflight_recovery.py:633-634, 721-722, 821-822, 911-915` |
| `_safe_rel_path` (formats only, does not gate) | `security/preflight_recovery.py:315` |
| `_atomic_write_text` / `_atomic_write_bytes` | `security/preflight_recovery.py:39 / 64` |
| `_get_protected_spans` | `security/preflight_recovery.py:88` |
| `fix_preflight_guard_issues` (521 lines, ~121 decisions) | `security/preflight_recovery.py:552` |
| `ask_preflight_guard_fix` | `security/preflight_recovery.py:396` |
| Private import of `_iter_project_py_files` | `security/preflight_recovery.py:902` |
| `_fix_drive_path` redefined inside the per-file loop | `security/preflight_recovery.py:942` |
| `BackupManager(session_id, backup_base_dir)` | `session/backup_manager.py:133` |
| `backup_file` / `restore_file` / `generate_diff` / `validate_file_integrity` | `session/backup_manager.py:210 / 288 / 359 / 450` |
| `MAX_PREFLIGHT_ATTEMPTS = 3` (canonical) | `security/preflight_merge.py:25` |
| Re-import of the bound | `security/preflight_recovery.py:34` |
| **Duplicated bound literal** | `security/preflight_guard_routes.py` (`_MAX_PREFLIGHT_ATTEMPTS`) |
| `preflight_guard_merge_node` | `security/preflight_merge.py:33` |
| Merge reads flags with `state.get(key, False)` → absent means **FAIL** | `security/preflight_merge.py:56-58` |
| `_merge_lists` returns `current_value + update_value` — associative, **NOT idempotent** | `routing/reducers.py:27-28` |
| Reducer bound to `pipeline`, `errors`, `warnings`, `verification_violations` | `routing/state_definition.py:603, 609, 610, 626` |
| Stale comment `"OK / BLOCKED / SKIPPED"` (actual values are `"OK"`/`"FAILED"`) | `routing/state_definition.py:62` |
| Graph nodes registered | `pipeline/orchestrator.py:591-594` |
| Current edge order (to change) | `pipeline/orchestrator.py:597-600` |
| Retry back-edge (to retarget) | `pipeline/orchestrator.py:627` |
| Section header says `LEVEL -1` | `pipeline/orchestrator.py:589` |
| `AUDITABLE_OPERATIONS` has no file-mutation op | `security/audit_logger.py:22-30` |
| Redaction matches only `key/token/secret/password` substrings | `security/audit_logger.py:34` |
| Bidi U+202A–U+202E listed in confusables | `security/encoding_scan.py:50-54` |
| `_PROTECTED_TOKEN_NAMES` exempts STRING/COMMENT/FSTRING | `security/encoding_scan.py:81-88` |
| Policy #3 is v1.0.0 | `policies/unicode-fix-policy.md:3` |
| Policy #3 documents `unicode_check` as `"PASS"`/`"FAIL"` (**wrong**) | `policies/unicode-fix-policy.md:54-56` |
| Policy #2 v2.1.0, the template to mirror | `policies/encoding-validation-policy.md:3` |
| README policy row is factually wrong | `README.md:188` **and** `README.md:510` |
| `path_resolver` **exists** (661 lines, single source of truth) | `shared/utils/path_resolver.py:1` |
| Test imports the private iterator by name | `tests/test_preflight_recovery_hardening.py:33` |
| Tests pass absolute in-root targets and expect success | `tests/test_preflight_recovery_hardening.py:90`, `tests/test_preflight_encoding_autofix.py:46` |

### Import cost measurements (for the N1 placement decision)

| Import | Time |
|---|---|
| `import sdlc_engine.security` | **6.9 s** (pulls `encoding_scan` → LLM pattern registry) |
| `import sdlc_engine` | **5.3 s** |
| `sdlc_engine/__init__.py` | 161 lines, imports only `typing` and `sys` |

---

## 5. Hallucination register

Claims that agents produced during analysis which were **checked and found false**. If any of
these reappears in an agent's output, reject that output.

| False claim | Truth | Verified at |
|---|---|---|
| "`path_resolver` does not exist" | Exists, 661 lines | `shared/utils/path_resolver.py:1` |
| "`BackupManager` is exported from `sdlc_engine.security`" | It is not; lives in `session/` | `session/backup_manager.py:133`; `security/__init__.py` has no such export |
| "`MAX_PREFLIGHT_ATTEMPTS` lives in `preflight_recovery.py`" | Defined in merge, re-imported | `preflight_merge.py:25`, `preflight_recovery.py:34` |
| "`node_windows_path_check` prints violating paths to stdout" | It calls `write_level_log` (file sink) | `preflight_nodes.py:288-345`; no `print` present |
| "`unicode_check` is `"PASS"`/`"FAIL"`" | `bool` in code; the *policy doc* is stale | `preflight_nodes.py:107,113,137,154` vs `unicode-fix-policy.md:54-56` |
| "Missing state keys default to PASS in merge" | `state.get(key, False)` ⇒ absent means **FAIL** | `preflight_merge.py:56-58` |
| "The windows scan is unbounded" | Bounded by the iterator default `cap=500` | `preflight_nodes.py:49, 292` |

---

## 6. Global rules that bind every agent

From `C:\Users\techd\.claude\CLAUDE.md` and `rules/`:

| Rule | Requirement |
|---|---|
| Plan mode (`CLAUDE.md` §1) | No work without a plan; this bundle is that plan's execution form |
| Issue first (`CLAUDE.md` §5) | Issue #352 opened before the branch; every commit references it |
| `rules/01` §2 | Never swallow exceptions silently; catch specific types; log with context |
| `rules/01` §3 | Structured logging with `extra={}`; no sensitive data; correlation ID |
| `rules/01` §5 | SRP and DRY; clear layering |
| `rules/05` | Never hardcode secrets; validate input; least privilege |
| `rules/11` | Only five `.md` at repo root; everything else under `docs/` |
| `rules/12` | Docstring on every public function/class/module; **zero** inline narration comments; `Raises:` required |
| `rules/44` | SRS gets a new FR under §3.1 and a §6 Change Log row |
| `rules/45` | UML + draw.io regeneration for affected diagram types |
| `rules/46` | `CLAUDE.md` Architecture section and README updated |
| Platform | Windows; source files ASCII-only (cp1252 safe) |
| Paths | Use `path_resolver`; never hardcode absolute paths |
| Model fallback | `sonnet → opus → fable` on rate limit; never escalate for slowness |

### Scope of "no inline narration comments"

Allowed: `TODO`, `FIXME`, `noqa`, `type: ignore`, lint suppressions, and comments that explain
**why** for a non-obvious algorithm. Banned: comments that narrate what the next line does.

Existing WHY-comments that must be **kept**, not deleted:
`preflight_merge.py:71-75`, `preflight_recovery.py:403`.

---

## 7. What this change does NOT do

Named deferrals. Each has an owner issue, so nothing is silently dropped.

| Deferred | Issue | Why deferred |
|---|---|---|
| No-progress fingerprint, poison classes, per-class circuit breaker | **L1** | Report-only S4 means the loop cannot thrash in this change; loop work is separable |
| Terminal `preflight_halted` node; fatal flags have no reader | **L2** | Routing change independent of the policy elevation |
| Audit hash chain, sequence numbers, retention parameter | **L3** | Evidentiary upgrade, orthogonal to policy text |
| Performance C3–C8 (list cache, per-file cap, dedupe, cap-before-resolve) | **P1** | Optimisation, not correctness |
| Split the 521-line `fix_preflight_guard_issues` | **R1** | Large refactor; pairs with elevated verification |
| Narrow the 19 broad `except Exception` sites | **R2** | Style/robustness sweep across unrelated modules |
| Trojan-Source bidi narrowing inside STRING/COMMENT | **SEC1** | Would change scan semantics; needs its own test matrix |

---

## 8. The one design decision that makes the rest safe

**Text findings are report-only in v2.1.0.**

The new text-integrity scanner (S4) populates new `FlowState` keys but does **not** influence
`unicode_check`. Consequences:

- The fixer has no branch for line-endings or lossy substitutions, so if those findings were
  wired into `encoding_check` they would fail every sweep with nothing mutating — a guaranteed
  three wasted full-project scans, then a silent force-continue.
- Because they are report-only, that failure class cannot be created by this change.
- It is pinned by a test: `test_text_findings_are_report_only` asserts that a project with a
  mixed-line-ending file yields a `unicode_mixed_line_endings` entry **and** `unicode_check is
  True`.

Any later change that wires these findings into the pass/fail decision must first implement the
L1 no-progress work.

---

## 9. New state keys

Declared as **plain types**, deliberately not `Annotated[..., _merge_lists]`. Under the reducer
a list would *accumulate* across retries (`reducers.py:27-28`), turning a five-file list into
fifteen after three attempts.

| Field | Type | Report-only? |
|---|---|---|
| `unicode_stdout_encoding` | `str` | yes |
| `unicode_stderr_encoding` | `str` | yes |
| `unicode_errors_policy` | `str` | yes |
| `unicode_lossy_substitutions` | `List[str]` | yes |
| `unicode_mixed_line_endings` | `List[str]` | yes |
| `unicode_control_char_files` | `List[str]` | yes |
| `unicode_bidi_files` | `List[str]` | yes |

Every key must appear in **both** `routing/state_definition.py` and `routing/step_keys.py`.
`unicode_check_error` currently has **no** `StepKeys` constant — this change adds it (N2).

---

## 10. Verification gates (authoritative copy)

```bash
python -m compileall -q sdlc_engine/security sdlc_engine/pipeline sdlc_engine/routing
python -c "import sdlc_engine.security as s; s.node_unicode_fix; s.MAX_PREFLIGHT_ATTEMPTS"
python -c "import sdlc_engine.pipeline.orchestrator"
python -c "from sdlc_engine.console_bootstrap import ensure_utf8_console"

# F2 — single bootstrap
grep -rn 'reconfigure(encoding\|io.TextIOWrapper' sdlc_engine/ scripts/ | grep -v console_bootstrap
#   expect: no output

# F3 — one retry bound
grep -rn "MAX_PREFLIGHT_ATTEMPTS *=" sdlc_engine/
#   expect: exactly one assignment

# F5 — graph order
grep -n "preflight_guard_windows\|fix_preflight_guard" sdlc_engine/pipeline/orchestrator.py

# DRY
grep -rn "def _iter_project_py_files" sdlc_engine/security/
#   expect: one definition in scan_utils.py + alias declarations

# Policy #2 baseline must stay 152/152
python -m pytest tests/test_encoding_scan.py tests/test_preflight_encoding_autofix.py \
  tests/test_encoding_validation_policy.py tests/test_windows_path_policy.py \
  tests/test_preflight_path_scan.py tests/test_preflight_recovery_hardening.py -q

python -m pytest tests/ -q
python scripts/secrets_check.py
```

**Pass:** Policy #2 baseline **152/152**; six new test files green; no new full-sweep failures;
`secrets_check` exits 0.
