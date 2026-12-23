# Encoding Validation & Strict UTF-8 Integrity Policy (Level 0 Pre-Flight Guard)

**Version:** 2.1.0
**Priority:** HIGH
**Status:** ACTIVE
**Stage:** Level 0 (Pre-Flight Sanity Guard, T = 0, Stage 0 Step #2)
**Graph Node:** `preflight_guard_encoding` -> `preflight_guard_merge`
**Scope:** Universal (Cross-platform: Windows, Linux, macOS; critical on Windows cp1252 default environments)

---

## 1. Purpose & Architectural Invariants

Legacy developer environments—most notably Windows default code page 1252 (cp1252/ANSI) and legacy text editors—frequently introduce silent byte corruptions, byte order marks (BOMs), disruptive typographical quotes or invisible zero-width characters in code syntax, and binary null bytes into source trees. Unlike the legacy v1.0.0 policy which naively enforced an ASCII-only constraint (breaking modern internationalization, non-Latin identifiers, and localized docstrings), Version 2.1.0 establishes strict UTF-8 as the single canonical encoding standard while introducing token-aware discrimination between syntax tokens and protected literal content.

This policy mandates 4 non-negotiable architectural invariants:

1. **Strict UTF-8 Validation:**
   - Zero corrupt byte sequences or unescaped legacy codepage bytes (e.g. cp1252, ISO-8859-1, Shift-JIS).
   - Every project Python source file must decode cleanly under strict UTF-8 without replacement characters (`errors="replace"`) or byte omission (`errors="ignore"`).
2. **BOM-Free Guarantee:**
   - Zero UTF-8 Byte Order Marks (`\xef\xbb\xbf` / `b'\xef\xbb\xbf'`) in file headers.
   - Windows text editors and PowerShell output streams frequently inject UTF-8 BOM headers, breaking shebang execution (`#!/usr/bin/env python3`), AST tokenizers, JSON/YAML parsers, and Unix tooling.
   - BOM headers must be detected and auto-stripped losslessly.
3. **Token-Aware Code Cleanliness & String/Docstring Immunity:**
   - Disruptive typographical characters in executable syntax tokens—such as curly/smart quotes (`“`, `”`, `‘`, `’`), non-breaking spaces (NBSP `\u00a0`, narrow NBSP `\u202f`), zero-width spaces (`\u200b`), and zero-width joiners/non-joiners (`\u200d`, `\u200c`)—cause catastrophic `SyntaxError` failures during tokenization.
   - These disruptive characters must be detected and normalized when found in code syntax tokens.
   - **Full Immunity:** Valid internationalized UTF-8 characters, non-Latin scripts, mathematical symbols, and emojis residing inside string literals (`STRING` tokens) and docstrings are 100% immune, protected, and preserved byte-for-byte.
4. **Null Byte Rejection & Line-Ending Hygiene:**
   - Zero embedded `\x00` null bytes across all project source files.
   - Null bytes indicate filesystem truncation, incomplete disk buffer flushes, or binary file contamination that crash Python C-API parsers with `ValueError: embedded null byte`.
   - File line endings must adhere to consistent LF or CRLF conventions without corrupt trailing byte sequences.

---

## 2. Detection Engine Architecture

The detection engine scans up to **500 project Python files** (`.py`) per execution using a high-throughput dual-pass scanner combining binary stream analysis and lexical token inspection.

### 2.1 Vendor Directory Exclusion
The scanner automatically isolates and ignores the canonical 19 vendor, virtual environment, session, and cache directories:
`.venv`, `venv`, `env`, `node_modules`, `site-packages`, `.git`, `__pycache__`, `dist`, `build`, `.tox`, `.mypy_cache`, `.pytest_cache`, `.eggs`, `sessions`, `.sdlc`, `.claude`, `.gemini`, `.ruff_cache`, `.hypothesis`, and `*.egg-info`.

### 2.2 Dual-Pass Scanner Pipeline

#### Pass 1: Binary Stream Inspection
The file is read as raw bytes (`open(path, "rb")`):
- **BOM Header Check:** Evaluates `content.startswith(b"\xef\xbb\xbf")`. If matched, the file path is registered in `encoding_bom_files`.
- **Null Byte Scan:** Evaluates `b"\x00" in content`. Files containing null bytes are registered in `encoding_non_utf8_files` as corrupt and unrepairable.
- **Strict UTF-8 Decode Verification:** Evaluates `content.decode("utf-8")`. If a `UnicodeDecodeError` is raised, the file contains invalid multi-byte sequences or raw legacy codepoints (e.g. `\x80-\xff` from cp1252) and is registered in `encoding_non_utf8_files`.

#### Pass 2: Lexical Token Inspection via `tokenize`
Files that successfully decode as UTF-8 are passed into Python's lexical tokenizer `tokenize.tokenize(io.BytesIO(content).readline)`:
- **String & Docstring Immunity:** Tokens of type `tokenize.STRING` (including docstrings, f-strings, and string constants) and `tokenize.COMMENT` are classified as protected payload. Valid UTF-8 internationalized characters within these spans are exempted from syntax cleanliness checks.
- **Code Syntax Token Scan:** All non-string, non-comment tokens (`NAME`, `OP`, `NUMBER`, `INDENT`, `DEDENT`, whitespace) are scanned for disruptive codepoints:
  - Smart/curly single quotes: `‘` (`\u2018`), `’` (`\u2019`)
  - Smart/curly double quotes: `“` (`\u201c`), `”` (`\u201d`)
  - Non-breaking spaces: NBSP (`\u00a0`), narrow NBSP (`\u202f`)
  - Zero-width & invisible format characters: Zero-width space (`\u200b`), zero-width non-breaking space (`\ufeff` in body), zero-width joiner (`\u200d`), zero-width non-joiner (`\u200c`), directional markers (`\u200e`, `\u200f`, `\u202a`–`\u202e`)
- Files containing disruptive characters in syntax positions are recorded in `encoding_disruptive_files`.
- **Tokenization Fallback:** If `tokenize.tokenize` raises a `tokenize.TokenError` or `IndentationError` caused by disruptive characters, the scanner falls back to line-by-line inspection with AST docstring span masking to locate the corrupt token coordinates.

### 2.3 Scan Limits & Performance Bounds

| Parameter | Value | Rationale |
|:---|:---|:---|
| Max files scanned | 500 | Prevents scan starvation and timeouts on large mono-repositories |
| Error reporting cap | First 3 files per violation category | Keeps FlowState payloads and log output concise and actionable |
| Scan Timeout | 10 seconds total | Guarantees deterministic T = 0 stage completion |

---

## 3. Auto-Fix Strategy & Transactional Rollback

When repairable violations are detected (`encoding_bom_files` or `encoding_disruptive_files`), `fix_preflight_guard_issues` executes an atomic, transactional repair pipeline:

1. **Transactional Pre-Modification Backup (`BackupManager`):**
   - Creates an exact byte-for-byte backup in `sessions/{session_id}/backup/` with microsecond timestamp and UUID suffix.
   - Backup creation is **fail-closed**: if backup creation fails (e.g., disk full, permission denied), file repair is immediately aborted.
   - Backups are restricted strictly to files verified to contain repairable defects, avoiding backup amplification.
2. **Lossless BOM Header Removal:**
   - For files in `encoding_bom_files`, the leading 3-byte sequence (`b"\xef\xbb\xbf"`) is sliced off (`content_bytes[3:]`), preserving all subsequent bytes with absolute byte fidelity.
3. **Token-Constrained Syntax Normalization:**
   - Normalizes disruptive smart quotes outside string literals to standard ASCII equivalents:
     - `“` (`\u201c`) and `”` (`\u201d`) $\to$ `"`
     - `‘` (`\u2018`) and `’` (`\u2019`) $\to$ `'`
   - Normalizes non-breaking spaces outside string literals to standard ASCII whitespace:
     - `\u00a0` and `\u202f` $\to$ ` ` (`\x20`)
   - Strips zero-width and invisible control characters (`\u200b`, `\u200c`, `\u200d`, `\ufeff`) from code syntax tokens.
   - **Zero String Mutation:** Characters inside string and docstring tokens are left completely untouched.
4. **Atomic Sibling File Writeback (`_atomic_write_text`):**
   - Writes normalized content strictly encoded in UTF-8 without BOM to a temporary sibling file (`.filename.tmp.PID_TID_UUID`).
   - Atomically replaces target file via `os.replace` to prevent file truncation on process crash and resolve Windows file-sharing locks (`WinError 32`).
5. **Post-Fix AST Verification & Rollback:**
   - Repaired files are immediately validated via `compile(repaired_source, file_path, "exec")` and re-scanned for strict UTF-8 decode.
   - **Syntax Failure / Corruption Detected:** Immediate non-destructive rollback via `BackupManager.restore_file()` or in-memory original byte restoration.
   - **Verification Pass:** Emits unified diff to `sessions/{session_id}/backup/diffs/{step}_{label}_{timestamp}.diff`.
6. **Non-Auto-Fixable Boundary:**
   - Files containing null bytes (`\x00`) or irrecoverable non-UTF-8 corrupt byte streams cannot be safely auto-repaired without risking data loss. They are flagged in `encoding_non_utf8_files` and routed to the human operator for manual review.

---

## 4. Recovery Loop & Bounds

- **Retry Budget:** `MAX_PREFLIGHT_ATTEMPTS = 3` (enforced in graph routing via `ask_preflight_guard_fix`).
- **Interactive Terminal Resolution:** In interactive environments (`sys.stdin.isatty() == True`), prompts operator with explicit action choices:
  - `[auto-fix]`: Strip BOMs and normalize disruptive code syntax tokens.
  - `[skip]`: Proceed with current files (logs non-blocking warnings).
  - `[abort]`: Halt pipeline execution immediately to allow manual remediation.
- **Headless & CI/CD Default:** When `sys.stdin.isatty() == False`, automatically defaults to `auto-fix` for repairable violations, preventing pipeline stalls.
- **Escalation Protocol:** If irrecoverable violations (`encoding_non_utf8_files`) persist after 3 attempts or if auto-fix rollback occurs:
  - Sets `preflight_fatal_failure = True`.
  - Escalates to Human-in-the-Loop (HITL) protocol per `human-in-the-loop-escalation-policy.md`.
- **State Synchronization:** On successful check pass or verified auto-fix completion, `preflight_guard_merge_node` cleanses all error flags and registers `encoding_check = True`.

---

## 5. FlowState Contract Specification

| Field | Type | Description |
|:---|:---|:---|
| `encoding_check` | `bool` | `True` if all scanned files pass strict UTF-8, BOM-free, null-free, and token-clean checks; `False` if violations detected |
| `encoding_bom_files` | `List[str]` | Relative paths of project files containing UTF-8 BOM (`\xef\xbb\xbf`) headers ([] on pass) |
| `encoding_non_utf8_files` | `List[str]` | Relative paths of project files containing corrupt non-UTF-8 bytes or null bytes (`\x00`) ([] on pass) |
| `encoding_disruptive_files` | `List[str]` | Relative paths of project files containing smart quotes, NBSP, or zero-width spaces in code syntax tokens ([] on pass) |
| `encoding_check_error` | `Optional[str]` | Concise violation summary reporting first 3 problem files per category (None on pass) |
| `preflight_status` | `str` | `"OK"` (all checks passed) or `"FAILED"` (triggering recovery / HITL) |
| `preflight_guard_errors` | `List[str]` | Cumulative error strings across Level 0 pre-flight guard checks ([] on all checks pass) |
| `auto_fix_complete` | `bool` | `True` when preflight checks pass or auto-fix succeeds with zero residual errors; `False` otherwise |
| `auto_fix_applied` | `List[str]` | Cumulative list of auto-fixes applied across recovery iterations |
| `preflight_retry_count` | `int` | Pre-flight retry attempt counter (1..3) |
| `preflight_fixes_applied` | `List[str]` | Applied repair notifications from current recovery run |
| `preflight_fix_errors` | `List[str]` | Any fix, validation, or rollback errors encountered during recovery |
