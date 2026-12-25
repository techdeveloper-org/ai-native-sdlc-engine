# Intelligent Decision Engine Policy (v2.0.0)

**Status:** Reference only (not enforced)

**Applies to:** Level 2, Steps 0 and 1

---

## What this policy is not

There is no decision engine. No component reads a task, weighs risk and
complexity and picks a pipeline, a skill or an agent, and no LLM is called to
make a routing decision. Nothing here blocks a run.

Risk selects no route. The risk level from the call graph is written into the
Step 1 prompt as information.

Which steps run depends on the run mode (`--invoked-by`, `CLAUDE_HOOK_MODE`),
not on this policy. The routes that do depend on the task or on user input are
the three below.

---

## Route 1: template fast path (user-supplied only)

The fast path is taken only when the user passes
`--orchestration-template=PATH` (or sets `CLAUDE_ORCHESTRATION_TEMPLATE`). No
task text, score or risk level selects it.

| Item | Behaviour |
|------|-----------|
| Required fields | `task_type`, `complexity`, `skill` or `skills`, `agent` or `agents` |
| Skipped | Step 0 (call-graph scan and project context) and Step 1 (planning, routing, standards selection) |
| Continues at | Step 2 (issue tracking) |
| Complexity | 1-10; a value outside the range is brought into it with a warning |
| Unknown skill or agent name | Warning on stderr; the run continues. Only the local claude-global-library is checked |
| Missing file, bad JSON, missing field or non-numeric complexity | Template ignored with a warning; the normal path runs |

---

## Route 2: skipping the Step 0 call-graph scan

| `WORKFLOW_FAST_MODE` | Step 0 call-graph scan |
|----------------------|------------------------|
| unset or `auto` | Skipped when the Level 1 combined score (1-25) is above 0 and below 8 |
| `1` | Skipped |
| `0` | Run |

This skips the Step 0 scan only. Step 0 project context and Step 1 still run,
and Step 1 builds the call graph again for its own impact analysis, so the skip
saves little time. When the scan is skipped, Step 1 gets no call-graph
complexity boost.

---

## Route 3: decision-tree match on the task text

Step 1 looks for one collaboration pattern in claude-global-library.

- It compares words of the task text with words of each pattern's title and
  lead domain. Short words and common words are ignored. "Spring Boot" counts as
  one word.
- The highest overlap wins. A tie inside one domain goes to that domain's
  default pattern; any other tie, or no overlap, gives `unresolved`. It can also
  report `library_missing`.
- It reads neither the repository's technology stack nor any throughput or
  performance requirement.
- The result (domain, pattern, lead agent, skills) is put into the Step 1 prompt
  and the `routing` state key. It changes no graph route.
