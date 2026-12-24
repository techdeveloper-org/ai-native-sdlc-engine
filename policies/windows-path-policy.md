# Windows Path Validation Policy (Level 0 Pre-Flight Guard)

**Version:** 3.1.0
**Priority:** HIGH
**Status:** ACTIVE
**Stage:** Level 0 (Pre-Flight Sanity Guard, T = 0)
**Graph Node:** `preflight_guard_windows` -> `preflight_guard_encoding` -> `preflight_guard_unicode` -> `preflight_guard_merge`
**Scope:** every platform (Linux, macOS, Windows, CI)

---

## 1. Purpose & Architectural Invariants

Hardcoded Windows-style paths (`C:\Users\...`, `D:\projects\...`) in Python source files cause cross-platform execution failures on Linux/macOS and in containerized CI/CD pipelines. This policy requires:
1. Forward slashes (`/`) or `pathlib.Path` / `os.path.join` across all project Python source files.
2. No drive-letter backslash paths in code or comments. Drive paths written with forward slashes (`C:/...`) are warnings.
3. Strict preservation of Python escape sequences (`\n`, `\t`, `\r`, etc.) and docstring examples.
4. Fail-closed, non-destructive file operations with atomic rollback guarantees.

---

## 2. Detection Engine Architecture

Detection and auto-fix share one analyser, `sdlc_engine/security/path_scan.py`, so they cannot disagree. The scan covers up to **5000 project Python files**; if there are more, the check **fails** and its error says so, also when it lists violations, rather than passing unchecked files.

### 2.1 Vendor Directory Exclusion
19 vendor, virtual environment, session and cache directories are ignored: `.venv`, `venv`, `env`, `node_modules`, `site-packages`, `.git`, `__pycache__`, `dist`, `build`, `.tox`, `.mypy_cache`, `.pytest_cache`, `.eggs`, `sessions`, `.sdlc`, `.claude`, `.gemini`, `.ruff_cache`, `.hypothesis`, and `*.egg-info`.

### 2.2 What Is Inspected
- `str` and `bytes` literal **values**, f-string text, and comments.
- Docstrings are ignored.
- A file with a syntax error is scanned line by line and only reported.

### 2.3 Is It a Path?
A candidate is a drive letter, colon and backslash not preceded by a letter, digit, `_`, `?`, `\` or `/` (so UNC, `\\?\` and URL forms are exempt). It is ignored when it is an escape or label (`f:\n`), a lowercase drive with nothing after it (`y:\`), followed by a space or a regex class with a quantifier, or when the first segment has no letter or digit.

A non-raw literal whose backslash became a control character (`\t`, `\n`, `\b`, ...) is judged when the value **starts** with a drive letter and colon followed by it:
- `C`, `D`, `E` and `G`: reported before any non-space character.
- Every other letter: only a **warning**, whatever follows, and it never fails the check. `"F:\new"` or `"H:\new folder\report.csv"` cannot be told reliably from ordinary text such as `"y:\nyes"` or `"Q:\nOpen it\nSee README.md"`.

A space or another backslash directly after the eaten escape is neither reported nor warned about for those other letters.

### 2.4 Warnings
A drive letter followed by `:/` in a string or comment, and the eaten escapes of section 2.3 on other drive letters, are warnings with file and line. They are logged and listed in `windows_path_warnings`, which the MCP tool `check_project` returns as `warnings` even when the check passes. They never fail the check and are never rewritten. URLs such as `file:///C:/...`, docstrings and `path-ok` lines are not warned about.

### 2.5 Exemptions
- A `path-ok` comment on any line of the literal.
- Test files (`tests/`, `test/`, `test_*.py`, `*_test.py`, `conftest.py`): findings only warn and are never rewritten.

---

## 3. Auto-Fix Strategy & Transactional Rollback

**Invariant:** the auto-fix never changes a code string. Only comments are rewritten, and the syntax tree must be identical afterwards.

### 3.1 Converted
Comments that start a drive path and show none of the signs of section 3.2. Only the backslashes from the drive letter onwards become `/`; the words before and after the path are kept, so `# see C:\tmp for details` becomes `# see C:/tmp for details`. The rule reads signs, not meaning: a backslash that shows none of them is taken as a separator, so `# C:\out+\t` becomes `# C:/out+/t`.

### 3.2 Reported for a Manual Fix
Every path in a code string (`str`, `bytes` or f-string), unparseable files, non-UTF-8 files, and comments where the text from the drive letter onwards shows one of these signs:
- a `< > : " | ? *` character, or a tab or other control character;
- a space before a backslash;
- regular-expression syntax;
- a directory holding a space outside a well-known Windows folder name such as `Program Files`;
- a backslash directly after a quote, comma, semicolon, equals sign or opening bracket (`# C:\tmp,sep='\t'`);
- a one-letter escape such as `\t` after a punctuated name.

Each is reported with file, line and reason. A program may depend on the exact characters of a string in ways no static analysis can rule out (even `open(p).name` returns them), so these are for a person to change.

### 3.3 Safety Steps
1. Fail-closed backup before any write, only for files that will change.
2. Splice the new text into the original bytes; the BOM and line endings are preserved.
3. Verify that the syntax tree is identical to the original, then `compile()`. On failure nothing is written.
4. Atomic writeback through a temporary sibling file and `os.replace`; file permissions are kept.
5. On post-write validation failure, restore from backup.

---

## 4. Recovery Loop & Bounds

- **Retry Budget:** `MAX_PREFLIGHT_ATTEMPTS = 3` (enforced in graph routing / `ask_preflight_guard_fix`).
- **Read-only plan run:** with `--invoked-by=plan` the check reports but never offers or applies the auto-fix; the run lists the files and continues to Level 1.
- **Interactive Resolution:** interactive terminals offer `[auto-fix/skip]`.
- **Non-Interactive Default:** `auto-fix` when `sys.stdin.isatty() == False`.
- **Unfixed problems:** before Level 1, a run with a terminal asks to continue or abort (unless the person already chose skip). A headless run continues with a list of the files, or stops with exit code 1 when `SDLC_STRICT_PREFLIGHT=1`.
- **No progress:** a fix pass that changes no file (nothing fixable, backup or write refused) is not repeated. The run continues to Level 1 with the errors reported, and `preflight_fatal_failure` is not set.
- **Failure Escalation:** only when 3 passes that each changed something still leave the check failing is `preflight_fatal_failure = True` set; the run continues to Level 1.
- **Manual-Only Findings:** when the path check is the only failure and nothing is auto-fixable, the run goes straight to Level 1 with the findings logged; no retries.
- **State Cleanup:** on a passing check, `preflight_guard_merge_node` clears `preflight_guard_errors`.

---

## 5. FlowState Contract Specification

| Field | Type | Description |
|:---|:---|:---|
| `windows_path_check` | `bool` | `True` if no backslash paths exist or `project_root` is not a directory; `False` if detected, if the scan was truncated or if it failed |
| `windows_path_check_error` | `Optional[str]` | Truncated error message containing first 2 problem files, e.g. `Backslash paths found: app.py, utils.py`, followed by the truncation notice when more than 5000 files exist (None on pass) |
| `windows_path_violating_files` | `List[str]` | Relative paths of non-test project files with Windows drive paths, plus files that could not be read (POSIX forward slashes, [] on pass) |
| `windows_path_warnings` | `List[str]` | `<kind>: <path>:<line>` for each warning of section 2.4; present on pass and on failure, never changes the result |
| `preflight_status` | `str` | `"OK"` (all checks passed) or `"FAILED"` (triggering recovery) |
| `preflight_guard_errors` | `List[str]` | Errors encountered across pre-flight guard checks and recovery ([] on all checks pass) |
| `auto_fix_complete` | `bool` | `True` when preflight checks pass or auto-fix succeeds with zero errors; `False` otherwise |
| `auto_fix_applied` | `List[str]` | Cumulative list of auto-fixes applied |
| `preflight_retry_count` | `int` | Attempt counter (reaches 4 when the attempts are used up) |
| `preflight_fixes_applied` | `List[str]` | Applied repair notifications from current recovery run |
| `preflight_fix_errors` | `List[str]` | Any fix or validation errors encountered |
