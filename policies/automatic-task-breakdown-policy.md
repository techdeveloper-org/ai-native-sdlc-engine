# Automatic Task Breakdown Policy (Guidance, not enforced)

**Policy:** 16 (automatic-task-breakdown)
**Enforcement level:** none. The engine creates no tasks and tracks none, and
nothing blocks work that has no task list.

## Guidance

- The session may track its work with Claude Code's own task tools.

## What the engine does

- Step 1 assembles the orchestration prompt. It splits the request into no
  tasks and writes no `task.md` or `task-breakdown.json`.
- Tasks supplied by the caller, in the `tasks` list of an
  `--orchestration-template` file, become the "Implementation Checklist" of the
  GitHub issue. Each entry is shown by its first non-empty `description`,
  `name`, `title` or `id`, and a plain string as it is. An entry with none of
  these is skipped. The first 10 are shown, followed by "N more not shown."
- Without a template, `step1_tasks` is empty and `step1_task_count` (also
  `task_count` in the flow trace) is a placeholder value of 1, not a count. With
  a template it is the number of entries in `tasks`, skipped ones included.

## Pieces that do not run

| Where | State |
|-------|-------|
| `sdlc_engine/nodes/architecture/01-task-breakdown/task_auto_analyzer.py` | No caller |
| `mcp-pre-tool-gate` (separate repository) `task-breakdown-pending` check | Inactive: nothing writes the flag |
| `hooks/pre_tool_enforcer/` task breakdown check | Inactive: the hook is not registered (ADR-006) |

Other task-related warnings are listed in `task-phase-enforcement-policy.md`.
