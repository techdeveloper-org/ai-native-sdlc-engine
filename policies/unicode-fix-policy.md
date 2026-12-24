# Unicode UTF-8 and Text Integrity Policy

**Version:** 2.1.0
**Priority:** CRITICAL
**Status:** ACTIVE
**Scope:** Level 0 (Pre-Flight Sanity Guard), Step 3 of 3. It runs in the pipeline only. The `unicode_check` console setup is Windows only; the text audit runs on every platform.

---

## 1. Purpose

Windows consoles default to a legacy codepage, so printing non-ASCII text can crash with
`UnicodeEncodeError`. This policy configures the standard streams and records text-shape
problems in project files.

The `sdlc-tools` plugin and MCP server do not run this policy: `check_project` and `fix_project`
run the Windows path and encoding checks only, so neither returns text-audit findings.

## 2. Console bootstrap

- The engine and its pipeline scripts use `sdlc_engine/console_bootstrap.py::ensure_utf8_console()`.
- Three places set up their own streams and are exceptions:
  - `sdlc_engine/mcp/push_gate/server.py`, which must stay self-contained.
  - `hooks/stop_notifier/helpers.py` (the live `Stop` hook), on Windows, with `errors="replace"`.
  - `hooks/policy_tracking_helper.py` (imported by hook packages), on Windows, with `errors="replace"`.
- The shared bootstrap sets streams to UTF-8 with `errors="backslashreplace"`, so it replaces nothing with `?`. The two hook exceptions can.
- `reconfigure()` is tried first, then a `TextIOWrapper` over the stream buffer.
- A successful result is cached for the process. `stdin` is handled on every call that passes it.
- The function does not raise on a stream error: it logs a warning, and reports `supported=False`
  when neither stdout nor stderr could be configured.
- **Piped input:** when stdin is not a terminal, the pipeline CLI sets it to UTF-8 before reading the
  prompt, on every platform. A byte that is not valid UTF-8 is kept as a `\xNN` escape, so a
  program that pipes another codepage must convert to UTF-8 first.

## 3. Text integrity audit (report-only)

`sdlc_engine/security/unicode_scan.py` inspects up to 500 project `.py` files for mixed line
endings, C0/C1 control characters, bidirectional controls and replacement characters.
Each non-empty category prints one warning on stderr with the file count and up to 5 paths.
When the project has more than 500 `.py` files, a further warning says the audit was truncated.
A retry of Level 0 prints the warnings again. A file that is not valid UTF-8 gets no character
findings here; the encoding check reports it. Zero-width characters are detected by the scanner
but are not recorded or reported.

These findings **never** change `unicode_check`. No repair path exists for them, so failing on
them would only exhaust the retry budget.

## 4. Success criteria

- `unicode_check` is `True` when at least one stream is UTF-8, or the platform is not Windows.
- `unicode_check` is never `True` on Windows when no stream could be configured.

## 5. Failure handling

- **Read-only plan run:** with `--invoked-by=plan` the check reports but never offers or applies the auto-fix; the run lists the files and continues to Level 1.
- Failure sets `unicode_check=False` and `unicode_check_error`. With a terminal on both stdin and
  stdout the user chooses auto-fix or skip; without one, auto-fix is selected automatically.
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

A pipeline run writes no Level 0 step log: the session folder is created by Level 1, after this
check. The findings are in graph state and in the stderr warnings.
