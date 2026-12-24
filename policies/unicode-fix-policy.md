# Unicode UTF-8 and Text Integrity Policy

**Version:** 2.1.0
**Priority:** CRITICAL
**Status:** ACTIVE
**Scope:** Level 0 (Pre-Flight Sanity Guard), Step 3 of 3. Console setup is Windows only; the text audit runs on every platform.

---

## 1. Purpose

Windows consoles default to a legacy codepage, so printing non-ASCII text can crash with
`UnicodeEncodeError`. This policy configures the standard streams and records text-shape
problems in project files.

## 2. Console bootstrap

- One implementation: `sdlc_engine/console_bootstrap.py::ensure_utf8_console()`. The only exception is `sdlc_engine/mcp/push_gate/server.py`, which must stay self-contained.
- Streams are set to UTF-8 with `errors="backslashreplace"`, so nothing is silently replaced by `?`.
- `reconfigure()` is tried first, then a `TextIOWrapper` over the stream buffer.
- A successful result is cached for the process. `stdin` is handled on every call that passes it.
- The function never raises; failure is reported as `supported=False`.

## 3. Text integrity audit (report-only)

`sdlc_engine/security/unicode_scan.py` inspects up to 500 project `.py` files for mixed line
endings, C0/C1 control characters, bidirectional controls and replacement characters.

These findings **never** change `unicode_check`. No repair path exists for them, so failing on
them would only exhaust the retry budget.

## 4. Success criteria

- `unicode_check` is `True` when at least one stream is UTF-8, or the platform is not Windows.
- `unicode_check` is never `True` on Windows when no stream could be configured.

## 5. Failure handling

- **Read-only plan run:** with `--invoked-by=plan` the check reports but never offers or applies the auto-fix; the run lists the files and continues to Level 1.
- Failure sets `unicode_check=False` and `unicode_check_error`; the user chooses auto-fix or skip.
- Retries are bounded by `MAX_PREFLIGHT_ATTEMPTS` and restart at the first Level 0 node.
- The auto-fixer writes only to regular files inside the project root that are not reached
  through a symlink or junction. A refused target is reported in `preflight_fix_errors`.

## 6. State output

| Field | Type |
|-------|------|
| `unicode_check` | bool |
| `unicode_check_error` | str or None |
| `unicode_stdout_encoding`, `unicode_stderr_encoding`, `unicode_errors_policy` | str |
| `unicode_lossy_substitutions`, `unicode_mixed_line_endings` | list of relative paths |
| `unicode_control_char_files`, `unicode_bidi_files` | list of relative paths |
