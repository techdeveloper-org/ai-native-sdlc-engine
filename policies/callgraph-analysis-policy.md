# CallGraph Analysis Policy

**Version:** 2.0.0
**Priority:** HIGH
**Status:** ACTIVE (report only)
**Updated:** 2026-12-25

---

## Purpose

The pipeline builds a static call graph of the project and uses it to tell the
planner and the implementer what depends on the code being changed, and to report
what a change broke. It is a report: no call graph result blocks a plan, a change
or a merge.

---

## Data Source

`build_call_graph()` in
`sdlc_engine/analysis/parsers/call_graph_builder_legacy.py`. A project root that
is not a directory gives no graph, and every analysis result then says
`call_graph_available: false`.

| Language | Files | How calls are found |
|----------|-------|---------------------|
| Python | `.py` | `ast` parsing |
| Java | `.java` | Regular expressions |
| TypeScript | `.ts`, `.tsx` | Regular expressions |
| Kotlin | `.kt` | Regular expressions |

For Java, TypeScript and Kotlin the result is approximate. Only calls written as
`receiver.method()` are seen, so a bare `method()` call is not counted. Calls in
comments and string literals (template expressions included) are ignored, as are
TypeScript regular expression literals. A regular expression is told apart from a
division by the text before it, so nested template literals, JSX text and unusual
expressions can be misread and hide or misplace calls near them. Each call is
attributed to the innermost function body found around it; a call outside every
body found has the caller `unknown`. Constructors are not recognised as
functions.

In Python, calls outside every function (module or class level) are not recorded,
so they never count as callers.

Files the graph does not cover are listed in `skipped_files` (first 50) and
counted in `skipped_files_count`:

| Reason | Meaning |
|--------|---------|
| `over_100kb` | A supported file larger than 100 KB |
| `parse_error` | A Python file that does not parse, or a file that could not be read |
| `unsupported_language` | `.js .jsx .mjs .cjs .go .rs .c .cc .cpp .h .hpp .cs .rb .php .swift .scala` |

Folders such as `.git`, `node_modules`, `venv`, `dist` and `build` are not read
and not listed. `CLAUDE_CG_MAX_FILES` caps the number of files read (no cap by
default); files beyond the cap are not listed. There is no sampling of large
graphs.

A callee is bound to a definition with confidence `high`, `ambiguous` or `none`.
The Step 1 analysis and `breaking_changes` give the high-confidence caller count
separately. `removed_methods` gives one count, `callers`, and no confidence
split.

---

## Where It Runs

### Step 0: Pre-Analysis

`get_orchestration_context()` scans the whole project and puts hot nodes, leaf
nodes and a complexity adjustment (+2, 0 or -1) in `call_graph_metrics`. The scan
is skipped when `WORKFLOW_FAST_MODE=1`, or by default when
`combined_complexity_score` is below 8; `WORKFLOW_FAST_MODE=0` forces it. The
template fast path skips it too.

### Step 1: Planning

`analyze_impact_before_change(project_root, target_files, task_description)`.
The target files are the source files the task text names that exist in the
project (a bare file name must be at the root or unique); they are stored in
`step1_target_files`. When the task names none, the figures cover the whole
project. This scan is not affected by `WORKFLOW_FAST_MODE`.

| Per-method risk | High-confidence callers, direct and indirect |
|-----------------|----------------------------------------------|
| low | 0-2 |
| medium | 3-7 |
| high | 8 or more |

The overall `risk_level` is `high` when a method has 5 or more such callers,
`medium` when one has 3 or 4, otherwise `low`. State keys:
`step1_call_graph_risk_level`, `step1_call_graph_danger_zones_count`,
`step1_call_graph_affected_methods_count`. No risk level requires a plan review.

### Step 4: Implementation

- `snapshot_call_graph()` stores the graph before the change in
  `step4_pre_change_graph`.
- With target files, `get_implementation_context()` fills `step4_call_context`
  and `step4_suggested_test_scope` (the pipeline runs no tests from it), and the
  direct high-confidence callers of the methods in those files are appended to
  the implementation prompt.

### Step 5: Review, after the merge

`review_change_impact(project_root, modified_files, pre_change_snapshot)` and the
quality gate run **after** the pull request is created and, with
`STEP11_AUTO_MERGE` unset or `1`, **after it is merged**. They cannot stop that
merge. When the PR was merged and something was found, a warning saying so is
added to `step5_review_issues`. Set `STEP11_AUTO_MERGE=0` to merge by hand after
reading the result. The review runs only when the PR step ran and Step 4
reported modified files. The result is in `step5_impact_review`:

| Field | Content |
|-------|---------|
| `breaking_changes` | Methods in modified files whose parameter list changed and that have callers (see the limit below) |
| `removed_methods` | Methods anywhere in the snapshot that are missing from the new graph and had a caller that still exists, marked `CRITICAL`, `POSSIBLE` or `UNRECOGNISED` (see below) |
| `orphaned_methods` | Methods in modified files that were called before and are not now |
| `new_edges`, `removed_edges` | Call edges that appeared or disappeared |
| `cyclomatic_change` | Average complexity before and after |
| `risk_assessment` | `safe`, `caution` or `risky` |

A removed method is `CRITICAL` when a call was bound to it. When several
definitions share the name, the call is not bound to any of them; each removed
one is then listed as `POSSIBLE`, because the caller may have meant another
definition. Unbound calls are not matched for names shared with a builtin or a
str/list/dict/set method (`get`, `append`, `open` and so on), so such a method is
listed only when a call was bound to it. A Java, TypeScript or Kotlin call with
the caller `unknown` counts only while the same file still makes a call of that
name outside every function.

The Java, TypeScript and Kotlin parsers stop recognising some definitions after
ordinary edits, for example a return type such as `Map<String, String>`, an
annotated parameter such as `@Named("id") int id`, or a callback parameter. So a
missing method in such a file is `UNRECOGNISED`, not `CRITICAL` or `POSSIBLE`,
while the file still names it outside comments, strings and `x.name` access. It
may still exist, or it may be gone while something else (a bare call, an import,
a variable, a definition under another class) still uses the name. A definition
the parser does not recognise is not compared, so its parameter change is not in
`breaking_changes`. For these languages only parameter names are compared, as
the regular expressions read them.

`step5_review_issues` names the first five entries, `CRITICAL` first, and counts
the rest; `step5_impact_review` has them all.

A renamed method appears under its old name in `removed_methods`. Removed
methods are warnings: they do not fail the quality gate. A changed signature
does, and the gate result (`step5_quality_gate`) is itself only reported.
Circular dependencies are not detected.

---

## Outside the Pipeline

The `analyze_project` tool of the plugin's MCP server returns the Step 1 analysis
with each list cut to 30 entries, the full length of every list in `totals`
(`skipped_files` included, although only its first 50 are kept), the
edge counts, and up to five direct callers per method in `top_callers`.

Some UML generators build a call graph of their own; they do not reuse the
pipeline's.

---

## Implementation

- Builder: `sdlc_engine/analysis/parsers/call_graph_builder_legacy.py`
- Analyzer: `sdlc_engine/analysis/call_graph_analyzer.py`
- Tests: `tests/test_call_graph_analyzer.py`,
  `tests/e2e/test_callgraph_analysis_policy.py`
