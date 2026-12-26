# Task and Phase Breakdown Policy (ADVISORY)

**Policy:** 15 (task-phase-enforcement)
**Enforcement level:** ADVISORY. Nothing in this repository blocks a tool call, a
step or a merge because of this policy.

## Guidance

- Break a non-trivial request into tasks before writing code.
- Split larger work into phases, and finish one phase before starting the next.
- Where you want a plan approved before anything is written, use Claude Code's
  own plan mode. The engine has no plan mode and no approval step.

## What the pipeline does

- Steps run in a fixed order. No step waits for approval, a task list or a phase.
- A failed Step 4 (implementation) does not stop the run. Step 5 still runs and
  still requests the pull request with the same auto merge setting
  (`STEP11_AUTO_MERGE`, on by default).
- When Step 4 failed, Step 5 adds a warning to `step5_review_issues` and Step 8
  adds one to the final summary. Routing and merge behaviour do not change.
  A dry run skips Step 4, which is not a failure, so it adds no warning.
- In full mode the Step 8 `execution-summary.txt` reports the run verdict
  (`OK`, `PARTIAL`, `FAILED` or `BLOCKED`) and warns about each step whose status
  is `ERROR`.
- Before an auto merge, Step 5 runs its own pre-merge check (layer 4 of
  `check_merge_conflicts_bulletproof`). It is meant to run the project's tests or
  compile it and to leave the pull request unmerged on failure. It is broken
  (#412): it runs `git bash -c ...`, which git rejects, so it refuses the auto
  merge for every project it detects as Python, Java, Node.js, Go or Rust,
  whether or not the tests pass. It does not check other project types. The pull
  request is still created and the later steps still run.
- The quality gate runs after the pull request and merge call. It does not run
  the project's tests or compile it.

## What exists for task breakdown

| Where | What it does | State |
|-------|--------------|-------|
| `mcp-post-tool-tracker` (separate repository) | `track_tool_usage` returns a warning when the flow-trace complexity is 6 or more and no `TaskCreate` was recorded | Warning only, and only when a client calls the tool |
| `mcp-pre-tool-gate` (separate repository) | Reports a block while a `task-breakdown-pending` flag exists | Inactive: nothing writes the flag |
| `hooks/pre_tool_enforcer/` | Task breakdown and skill selection checks | Inactive: the hook is not registered (ADR-006), and its dispatcher passes two arguments to these one-argument checks, so the error is swallowed and they never block |
| `hooks/post_tool_tracker/` | Phase complexity message and flag clearing | Inactive: the hook is not registered, and PostToolUse runs after the write, so it could only warn |

## The complexity scale

The `mcp-post-tool-tracker` warning only has input when the server reads the
engine's trace folder, `memory/logs/sessions/<session>/flow-trace.json` under
`SDLC_HOME`, `CLAUDE_HOME`, `~/.sdlc` or `~/.claude`. A version that reads only
its own data folder stays silent.

The warning above reads `final_decision.complexity` from the engine's
`flow-trace.json`, which is the Step 1 value on a **1-10** scale. It is not
`combined_complexity_score`, which is on a 1-25 scale.
