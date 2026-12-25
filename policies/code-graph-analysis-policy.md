# Code Graph Analysis Policy

**Version:** 2.0.0
**Stage:** Level 1, complexity calculation (`node_complexity_calculation`)
**Type:** Report only
**Script:** `sdlc_engine/analysis/code_graph_analyzer.py`, called by `sdlc_engine/analysis/complexity_calculator.py`

---

## Purpose

Give each project a complexity score from its source tree.

Report only: a size, density and fan-out based complexity score; no cycle detection, no coupling report, nothing blocked.

If cycle detection is added later, it warns only and never blocks.

---

## What is analyzed

- Extensions: `.py`, `.java`, `.js`, `.jsx`, `.mjs`, `.cjs`, `.ts`, `.tsx`, `.go`, `.kt`, `.rs`, `.cs`, `.cpp`, `.cc`, `.cxx`, `.c`, `.h`, `.hpp`.
- Skipped folders: `.git`, `__pycache__`, `.venv`, `venv`, `node_modules`, `dist`, `build`, `.tox`, `.eggs`, `.mypy_cache`, `.pytest_cache`, `.ruff_cache`, `coverage_html`, `htmlcov`, and any folder ending in `.egg-info`.
- Files over 100KB are skipped. At most 500 files are analyzed. Both counts are recorded as `skipped_over_size` and `skipped_over_cap`, and a warning is logged when either is above zero. The score then covers only the analyzed files.
- There is no time limit.
- The analysis is recomputed on every run. Nothing is cached and nothing is written into the project.

## Edges

Each import becomes an edge from the file to a name:

| Language | Read from | Name kept |
|---|---|---|
| Python | `ast`: `import X`, `from X import Y` | top-level module; relative imports without a module are ignored |
| Java | `import`, `extends`, `implements` | last part of the class name |
| JavaScript, TypeScript | `import ... from`, `require()` | last path segment up to its first dot |
| Go | `import` | last path segment |
| Kotlin and others | any `import a.b.c` text | last part |

Rust, C# and C/C++ files are counted as nodes, but their `use`, `using` and `#include` lines are not read.

**Import targets are not resolved to files.** Imported names, including external libraries, are nodes of their own. So no edge leads out of a target, betweenness is always 0, the longest path is at most 1, and the graph cannot contain a cycle. Resolving imports would raise scores and change when Step 0 skips the call graph, so it has not been done.

## Score

Each factor is 0 to 5. The sum is clamped to 1 to 25. In practice only the first, second and fourth factors can be above zero, so the graph score is at most 15.

| Factor | +1 | +2 | +3 | +4 | +5 |
|---|---|---|---|---|---|
| Nodes | >5 | >10 | >20 | >50 | >100 |
| Density | >0.02 | >0.05 | >0.10 | >0.15 | >0.20 |
| Max betweenness | >0.05 | >0.1 | >0.2 | >0.3 | >0.5 |
| Average fan-out | >1 | >3 | >5 | >7 | >10 |
| Longest path | >1 | >3 | >5 | >7 | >10 |

PageRank, clustering, component count and Lizard's cyclomatic numbers are recorded but do not change the score. Without Lizard the cyclomatic numbers are zero.

## Combined score

The other input is a simple 1 to 10 score of project size: number of Python files, lines of Python and number of declared dependencies.

```
simple_scaled = round(1 + (simple - 1) * 24 / 9)
combined      = round(simple_scaled * 0.3 + graph * 0.7)    # 1 to 25
```

The graph is **unavailable** when networkx is not installed, the project path does not exist, no file with a listed extension is found, or the analysis fails. A warning is logged, `graph_complexity_score` is empty and `combined = simple_scaled`.

## Where the score is used

- Step 0 skips the call graph when the combined score is below 8 (`WORKFLOW_FAST_MODE=0` forces the scan, `1` forces the skip).
- The Step 1 prompt states the combined score out of 25.
- `step1_complexity` defaults to the combined score divided by 2.5.

## Output

- State: `graph_complexity_score`, `combined_complexity_score`, `graph_metrics`, `cyclomatic_complexity_avg`.
- Report file: `<session log folder>/<session id>/graph-analysis.json`, where the session log folder is `logs/sessions` under the engine home (`SDLC_LOGS_DIR` overrides the logs root). It is never read back.

---

## Version History

| Version | Date | Changes |
|---|---|---|
| 2.0.0 | 2026-12-25 | Rewritten to match the code: report only, unresolved imports, no cache, all mapped extensions, recorded skips (#401) |
| 1.0.0 | 2026-03-07 | Initial version |
