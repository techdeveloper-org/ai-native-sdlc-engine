# Encoding Validation & Strict UTF-8 Integrity Policy (Level 0 Pre-Flight Guard)

**Version:** 3.0.0
**Priority:** HIGH
**Status:** ACTIVE
**Stage:** Level 0 (Pre-Flight Sanity Guard, T = 0, Stage 0 Step #2)
**Graph Node:** `preflight_guard_encoding` -> `preflight_guard_unicode` -> `preflight_guard_merge`
**Scope:** Universal (Cross-platform: Windows, Linux, macOS; critical on Windows cp1252 default environments)

---

## 1. Purpose & Architectural Invariants

Legacy developer environments—most notably Windows default code page 1252 (cp1252/ANSI) and legacy text editors—frequently introduce silent byte corruptions, byte order marks (BOMs), disruptive typographical quotes or invisible zero-width characters in code syntax, and binary null bytes into source trees. Unlike the legacy v1.0.0 policy which naively enforced an ASCII-only constraint (breaking modern internationalization, non-Latin identifiers, and localized docstrings), Version 3.0.0 establishes strict UTF-8 as the single canonical encoding standard while letting the Python compiler decide which characters are defects.

This policy mandates 4 non-negotiable architectural invariants:

1. **Strict UTF-8 Validation:**
   - Zero corrupt byte sequences or unescaped legacy codepage bytes (e.g. cp1252, ISO-8859-1, Shift-JIS).
   - Every project `.py` file (`.pyi` and `.pyw` files are not scanned) must decode cleanly under strict UTF-8 without replacement characters (`errors="replace"`) or byte omission (`errors="ignore"`).
2. **BOM-Free Guarantee:**
   - Zero UTF-8 Byte Order Marks (`\xef\xbb\xbf` / `b'\xef\xbb\xbf'`) in file headers.
   - Windows text editors and PowerShell output streams frequently inject UTF-8 BOM headers, breaking shebang execution (`#!/usr/bin/env python3`), AST tokenizers, JSON/YAML parsers, and Unix tooling.
   - BOM headers must be detected and auto-stripped losslessly.
3. **Compiler-Decided Code Cleanliness:**
   - A character is a defect only when it stops the file compiling. Typographical quotes, non-breaking spaces and zero-width characters in code do this.
   - Whatever Python accepts is left alone: identifiers in any script (including those containing ZWNJ or ZWJ where the running Python accepts them), strings, docstrings and comments.
4. **Null Byte Rejection & Line-Ending Hygiene:**
   - Zero embedded `\x00` null bytes across all project `.py` files.
   - Null bytes indicate filesystem truncation, incomplete disk buffer flushes, or binary file contamination that crash Python C-API parsers with `ValueError: embedded null byte`.
   - Line endings are not validated. The auto-fix preserves them byte for byte.

---

## 2. Detection Engine Architecture

The detection engine scans up to **5000 project Python files** (`.py`) per execution using a dual-pass scanner combining binary stream analysis and a compile check.

### 2.1 Vendor Directory Exclusion
The scanner automatically isolates and ignores the canonical 19 vendor, virtual environment, session, and cache directories:
`.venv`, `venv`, `env`, `node_modules`, `site-packages`, `.git`, `__pycache__`, `dist`, `build`, `.tox`, `.mypy_cache`, `.pytest_cache`, `.eggs`, `sessions`, `.sdlc`, `.claude`, `.gemini`, `.ruff_cache`, `.hypothesis`, and `*.egg-info`.

### 2.2 Dual-Pass Scanner Pipeline

#### Pass 1: Binary Stream Inspection
The file is read as raw bytes (`open(path, "rb")`):
- **BOM Header Check:** Evaluates `content.startswith(b"\xef\xbb\xbf")`. If matched, the file path is registered in `encoding_bom_files`.
- **Null Byte Scan:** Evaluates `b"\x00" in content`. Files containing null bytes are registered in `encoding_non_utf8_files` as corrupt and unrepairable.
- **Strict UTF-8 Decode Verification:** Evaluates `content.decode("utf-8")`. If a `UnicodeDecodeError` is raised, the file contains invalid multi-byte sequences or raw legacy codepoints (e.g. `\x80-\xff` from cp1252) and is registered in `encoding_non_utf8_files`.

#### Pass 2: Compile Check
A file that decodes as UTF-8 and contains non-ASCII text is compiled in memory. When compilation fails on a specific character, the file is recorded in `encoding_disruptive_files` with that line, column and codepoint. Only the first such character per file is reported. A failure for any other reason is not an encoding defect.

One case is warned about instead: a typographic quote that only closes a straight-quoted string gives `unterminated string literal`, which names no character. When the error is an unterminated string and the line Python reports holds `U+2018`, `U+2019`, `U+201C` or `U+201D`, the file and line are logged and listed in `encoding_warnings`. The quote is a likely cause, not a proven one, so the check does not fail and the file is never rewritten. Only that line is inspected: a quote on a later line of a multi-line string is not warned about.

Test files are reported in the log only; they are not counted and never changed.

### 2.3 Scan Limits & Performance Bounds

| Parameter | Value | Rationale |
|:---|:---|:---|
| Max files scanned | 5000; a larger project fails the check | Prevents scan starvation and timeouts on large mono-repositories |
| Error reporting cap | First 3 files per violation category | Keeps FlowState payloads and log output concise and actionable |

---

## 3. Auto-Fix Strategy & Transactional Rollback

The auto-fix changes a file only when that cannot change what a running program does.

| Finding | Action |
|:---|:---|
| Leading UTF-8 BOMs, rest is UTF-8 with no other coding cookie | All are removed |
| `U+00A0` or `U+202F` stopping compilation, outside indentation | Replaced with a space, only if the whole file then compiles; a file with more than 200 is reported |
| Smart quotes, zero-width, bidirectional and other characters | Reported, never changed |
| Typographic quote on the line Python reports for an unterminated string | Warned with file and line, never changed, never fails the check |
| Null byte, non-UTF-8 bytes, BOM with another coding cookie | Reported, never changed |

Each rewrite takes a backup first (fail-closed), writes atomically, is verified, and is restored if verification fails.

---

## 4. Recovery Loop & Bounds

- **No retry without progress:** when nothing can be auto-fixed (`encoding_manual_only`), or a fix pass changes no file (backup or write refused), the pipeline reports and continues without retrying.
- **Read-only plan run:** with `--invoked-by=plan` the check reports but never offers or applies the auto-fix; the run lists the files and continues to Level 1.
- **Retry Budget:** `MAX_PREFLIGHT_ATTEMPTS = 3` (enforced in graph routing via `ask_preflight_guard_fix`).
- **Interactive Terminal Resolution:** In interactive environments (`sys.stdin.isatty() == True`), prompts operator with explicit action choices:
  - `[auto-fix]`: Apply the rewrites in section 3.
  - `[skip]`: Proceed with current files (logs non-blocking warnings).
- **Headless & CI/CD Default:** When `sys.stdin.isatty() == False`, automatically defaults to `auto-fix` for repairable violations, preventing pipeline stalls.
- **Unfixed problems:** before Level 1, a run with a terminal asks to continue or abort (unless the person already chose skip). A headless run continues with a list of the files, or stops with exit code 1 when `SDLC_STRICT_PREFLIGHT=1`.
- **After the last attempt:** `preflight_fatal_failure = True` is set and the pipeline continues to Level 1. Manual-only findings and passes that change nothing do not set it.
- **State Synchronization:** `preflight_guard_encoding` sets `encoding_check` on every pass, including the pass after an auto-fix. `preflight_guard_merge_node` does not change it: it sets `preflight_status`, `auto_fix_complete`, `preflight_guard_errors` and `level_durations`, and on a failure also appends to `errors`.

---

## 5. FlowState Contract Specification

| Field | Type | Description |
|:---|:---|:---|
| `encoding_check` | `bool` | `True` if all scanned files pass strict UTF-8, BOM-free, null-free, and token-clean checks; `False` if violations detected |
| `encoding_bom_files` | `List[str]` | Relative paths of project files containing UTF-8 BOM (`\xef\xbb\xbf`) headers ([] on pass) |
| `encoding_non_utf8_files` | `List[str]` | Relative paths of project files containing corrupt non-UTF-8 bytes or null bytes (`\x00`) ([] on pass) |
| `encoding_disruptive_files` | `List[str]` | Relative paths of project files containing smart quotes, NBSP, or zero-width spaces in code syntax tokens ([] on pass) |
| `encoding_warnings` | `List[str]` | `path:line` notes on typographic quotes on the line Python reports for an unterminated string; never affects `encoding_check` |
| `encoding_manual_only` | `bool` | `True` when the check failed and no file has a safe rewrite |
| `encoding_check_error` | `Optional[str]` | Concise violation summary reporting first 3 problem files per category (None on pass) |
| `preflight_status` | `str` | `"OK"` (all checks passed) or `"FAILED"` (triggering recovery / HITL) |
| `preflight_guard_errors` | `List[str]` | Error strings from the latest merge pass ([] on all checks pass); the `errors` field accumulates them |
| `auto_fix_complete` | `bool` | `True` when preflight checks pass or auto-fix succeeds with zero residual errors; `False` otherwise |
| `auto_fix_applied` | `List[str]` | Cumulative list of auto-fixes applied across recovery iterations |
| `preflight_retry_count` | `int` | Pre-flight retry attempt counter (reaches 4 when the attempts are used up) |
| `preflight_fixes_applied` | `List[str]` | Applied repair notifications from current recovery run |
| `preflight_fix_errors` | `List[str]` | Any fix, validation, or rollback errors encountered during recovery |
