# Level 0 Recovery Policy

**Version:** 2.0.0
**Priority:** CRITICAL
**Status:** ACTIVE

---

## Purpose

Defines what happens when one or more Level 0 (Pre-Flight Sanity Guard) checks fail:
automatic fixes, user choice, retries and the escalation gate before Level 1. Level 0
covers Windows paths, encoding and console Unicode only. It does not look for lock
files, crashed earlier runs or corrupted caches.

---

## Recovery Flow

### Step 1: Display Status

Each failing check is printed to stderr as one `[LEVEL 0] <check> check failed: ...`
line. The PASS/FAIL table is shown on a terminal only, when the recovery question is
asked (both stdin and stdout are terminals); hook and Claude Code runs never show it.

```
[LEVEL 0 (PRE-FLIGHT SANITY GUARD)] VALIDATION CHECKS (1/3):
  [PASS] Unicode UTF-8 encoding: PASS
  [FAIL] Strict UTF-8 & Token Cleanliness: <details>
  [PASS] Windows path handling: PASS
```

### Step 2: User Choice

On a terminal two answers are offered:
1. **"auto-fix"** - Attempt the fixes in the table below
2. **"skip"** - Continue without fixing (user accepts risk)

**Warning:** any other answer (for example `no`), an empty line, end of input or a
read error also selects **auto-fix, which rewrites files**. The run prints a
`[LEVEL 0] WARNING:` line to stderr when it falls back this way. Type `skip` to keep
the files unchanged. Ctrl-C is not an answer; see below.

#### Ctrl-C at a Level 0 Prompt

The pipeline script (`scripts/3-level-flow.py`) handles Ctrl-C itself, so it never
selects an answer at this question or at the `continue/abort` question of the
escalation gate. What it does depends on the platform. The exit codes below are the
script's own; a wrapper such as `sdlc run` is interrupted too and may report another.

| Platform | What Ctrl-C does |
|----------|------------------|
| Linux, macOS (checked on Linux) | The whole run ends with exit code 0 and no answer is used. No further fix is applied and `preflight_status` is not set to `BLOCKED`. On some systems (seen with Python 3.14 and glibc 2.43) the process stays after the shutdown message until Enter is pressed |
| Windows console (checked on Python 3.13) | Nothing until the prompt is answered or the CLI's 300 second limit ends the run. The answer typed next is still obeyed, so anything but `skip` rewrites files, and at the gate `continue` carries on. The run reports the signal and exits with code 0 only after the pipeline has finished, even after `abort` |

In both cases the signal handler writes a `flow-trace.json` with status `interrupted`
to the current directory, except in a read-only plan run. To keep the files on
Windows, type `skip`; do not rely on Ctrl-C.

A program that runs the graph without the CLI's signal handler gets
`KeyboardInterrupt` at the prompt: the question then selects auto-fix with the
warning, and the gate aborts.

### Step 3: Without a Terminal

Without a terminal (hook mode, Claude Code, pipes) **auto-fix** is selected without
asking.

In a read-only plan run (`--invoked-by=plan`) no fix is offered or applied.

`--dry-run` does not protect files from Level 0: with any other command, for example
`--invoked-by=implement --dry-run`, auto-fix still rewrites project files.

---

## Retry Logic

| Parameter | Value |
|-----------|-------|
| Max fix passes | 3 |
| Retry scope | All 3 checks re-run after each fix pass |
| Fourth time round | No further fix; force-continue (see below) |

### Early Exits

Most real failures leave the loop after zero or one fix pass and go straight to the
escalation gate:

- **Read-only run**: no question and no fix.
- **Manual only**: the console check passes and no failing check has anything auto-fix
  can repair: no question and no fix.
- **No progress**: a fix pass changed no file: no further pass.
- **Skip**: the user chose `skip`.

The fourth time round is reached only when three passes each changed a file and a
check still fails.

### Escalation Gate

When a check still fails, the problems are listed on stderr (and appended to
`GITHUB_STEP_SUMMARY` when set):

- On a terminal with `CI` unset, the run asks `continue/abort`; `abort` or end of
  input stops it (for Ctrl-C see Step 2). It does not ask again if the user already
  chose `skip`.
- Otherwise the run continues, or stops when `SDLC_STRICT_PREFLIGHT=1`.

A stopped run has `preflight_status` `BLOCKED`.

---

## Auto-Fix Actions Per Check

| Check | Auto-Fix Action | Can Auto-Fix? |
|-------|-----------------|---------------|
| Unicode UTF-8 | None beyond the check: the check already configured the console with the same call, so a retry cannot repair it | Configured by the check itself |
| Encoding | Removes a UTF-8 BOM; replaces a non-breaking space that stops a file compiling ([encoding-validation-policy.md](encoding-validation-policy.md)). Everything else is reported. Test files are never changed | BOM and blocking non-breaking spaces only |
| Windows Paths | Rewrite drive paths in comments only; paths in code are reported. Test files are never changed ([windows-path-policy.md](windows-path-policy.md)) | Comments only |

---

## Backup Safety

All auto-fix operations that modify files MUST:
1. Create backup via BackupManager before any modification
2. Validate file integrity after modification
3. Restore from backup if validation fails
4. Generate diff for audit trail, one file per rewrite, named with the file stem, the
   time and a random suffix
5. Log all backup/restore operations

When the session log or backup folder cannot be created, the checks still run, a
warning is logged and no file is rewritten.

---

## Force-Continue Behavior

After 3 fix passes:
- No further fix is run and the run goes to the escalation gate
- `preflight_user_choice` is set to `force_continue` and `preflight_retry_count` to 4
- Logged: "[LEVEL 0 (PRE-FLIGHT SANITY GUARD)] Continuing to Level 1 despite unresolved checks..."
- `preflight_status` stays `FAILED`
- The escalation gate then applies: with `SDLC_STRICT_PREFLIGHT=1` and no terminal the
  run is blocked despite the message above

---

## State Output

| Field | Value |
|-------|-------|
| `preflight_user_choice` | "auto-fix", "skip" or "force_continue"; unset when no question was reached |
| `preflight_retry_count` | 0-3, or 4 on force-continue |
| `preflight_status` | "OK", "FAILED" or "BLOCKED" |
