# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/),
and this project adheres to [Semantic Versioning](https://semver.org/).

---

## [2.7.18] - 2026-12-26

### Fixed
- The automatic-task-breakdown policy and README now say what happens: guidance, not enforced. The engine creates and tracks no tasks and writes no `task.md` or `task-breakdown.json`; tasks in a caller-supplied orchestration template become the GitHub issue checklist (#413).
- The issue checklist shows each template task by its description, name, title or id, skips entries with none, and says how many are not shown after the first 10. It used to show only the id or an empty box, and cut the list silently (#413).
- The `plan` command says it analyses the project and assembles the orchestration prompt; it decomposes nothing. Its coverage phase label is `plan` (#413).
- `task_auto_analyzer.py` says it has no caller. `step1_task_count` is documented as a placeholder of 1 when no template supplies tasks; its value is unchanged (#413).
- The parallel execution and PR review documents no longer say this policy produces tasks (#413).
- The README stage matrix, the policy execution flow document and the CLAUDE.md pipeline heading no longer say Step 1 writes subtasks, runs a tracker script or decomposes and executes TODOs. The flow document also no longer says a hook checks that tasks were created or counts them, and marks its PostToolUse list as history, like the PreToolUse list (#413).

---

## [2.7.17] - 2026-12-26

### Fixed
- The task-phase-enforcement policy and README now say what happens: advisory only. There is no plan mode or approval step in the engine, a failed Step 4 does not block Step 5, and the quality gate runs after the pull request and merge call without running tests or a compile (#410). The separate Step 5 pre-merge check can refuse the auto merge; it is broken and refuses it for every detected Python, Java, Node.js, Go or Rust project (#412, not fixed here).
- When Step 4 fails, Step 5 adds a warning to `step5_review_issues` and Step 8 adds one to the final summary. A dry run that skips Step 4 adds no warning. Routing and auto merge are unchanged (#410).
- In full mode the Step 8 `execution-summary.txt` is no longer overwritten by the one-line quick summary: `step8_summary_saved` is now declared in FlowState. The file keeps that line as its first line, so the Stop hook still reads it, and its `Status` is the run verdict (`OK`, `PARTIAL`, `FAILED` or `BLOCKED`) with a warning per failed step, where it always said `COMPLETED` (#410).
- Hook docstrings say the task-breakdown and skill-selection checks cannot block through the dispatcher, and that the phase complexity check is a warning only. The hooks stay unregistered (#410).

## [2.7.16] - 2026-12-26

### Fixed
- The intelligent decision engine policy and README now say what happens: reference only; there is no decision engine. The fast path is chosen only by a user-supplied `--orchestration-template`, a combined score below 8 only skips the Step 0 call-graph scan (Step 1 builds the graph again), risk selects no route, and the decision tree matches words of the task text only (#408).
- "Spring Boot" is scored as one word, so it no longer routes to the assembly and boot architecture pattern (#408).
- The dry-run summary shows complexity out of 10, not 25, and shows the path of the saved prompt instead of `N/A` (#408).
- A template complexity outside 1-10 is brought into the range with a warning, and a template skill or agent name that the local library does not have is warned about. The run continues (#408).
- `--help`, comments and logs say the template path skips Step 0 and Step 1 and continues at Step 2 (#408).

## [2.7.15] - 2026-12-26

### Fixed
- The architecture script mapping policy and README now say what happens: reference only; no script is mapped or resolved from task intent. The claimed Flyway, Liquibase and OpenAPI mapping does not exist (#405).
- The policy is now an inventory: what Step 1 runs, the three scripts Level 1 runs from `sdlc_engine/context/architecture/` and the manual one beside them, what is in `scripts/architecture/`, who can read `failure-kb.json`, and which files have no caller. No file is deleted and behaviour is unchanged (#405).

## [2.7.14] - 2026-12-26

### Fixed
- The cross-project patterns policy and README now say what happens: report only; Level 1 detects technology names from the current project's files and nothing uses them. Sibling repositories are not scanned, and no snippet or approved pattern is applied (#403).
- `patterns_detected`, `pattern_metadata` and `pattern_detection_available` are set on a context cache hit too, and `pattern_detection_available` is declared in FlowState, so it is no longer dropped (#403).
- `pattern_metadata.categories` holds the names per category instead of an always-empty list; the always-empty `confidence_scores` is removed. Detection runs once per run, not twice (#403).
- Any `.yml` or `.yaml` file was reported as `kubernetes`. It now takes a `k8s` or `kubernetes` folder, or a YAML file with both `apiVersion:` and `kind:` (#403).
- Manifest words match whole words, ignoring case, so `motorsport` is not `mongodb` and `redistribution` is not `redis`. `oauth2client`, `oauth2orize`, `pysqlite3` and `rediscluster` are listed, so they are still found (#403).
- The documentation update policy no longer lists a detected technologies section that Step 7 never writes (#403).

## [2.7.13] - 2026-12-25

### Fixed
- The code graph analysis policy and README now say what happens: report only, a size, density and fan-out based complexity score; no cycle detection, no coupling report, nothing blocked. Import targets are not resolved to files (#401).
- The code graph is recomputed on every run instead of reusing `.claude-graph/graph-analysis.json` forever. Nothing is written into the project; the report goes to the session log folder (#401).
- Without networkx, or when no source file matches, a warning is logged and the combined score is the simple score rescaled to 1-25 instead of empty (#401).
- Kotlin, Rust, C#, C/C++, JSX and TSX files are scanned, `*.egg-info` folders are not, and files left out by the 100KB and 500-file limits are counted and warned about (#401).

### Removed
- The two unused or duplicate copies of the code graph analyzer and its unused 10 second timeout constant; the one copy is `sdlc_engine/analysis/code_graph_analyzer.py` (#401).

## [2.7.12] - 2026-12-25

### Fixed
- The call graph analysis policy and README now say what happens: it is report only, the review and quality gate run after PR auto-merge, Java, TypeScript and Kotlin are approximate, and there is no plan-review gate, cycle detection or sampling (#399).
- Removed or renamed methods that had callers are reported as `removed_methods`, marked CRITICAL, or POSSIBLE when the name is shared and the call could not be bound. They are warnings and fail no gate. A warning is added when the PR was already merged (#399).
- A Java, TypeScript or Kotlin method the parser no longer recognises, whose file still names it, is `UNRECOGNISED` rather than removed (#399).
- `analyze_project` totals give the full number of skipped files (#399).
- The quality gate policy and README no longer say a removed method or a cycle blocks the merge, or that blast-radius regressions are checked (#399).
- A Java, TypeScript or Kotlin call outside every function no longer counts as a surviving caller once that file stops making it (#399).
- TypeScript regular expression literals are no longer read as strings or comments (#399).
- README no longer says call graph diffs are attached to the PR, and `uml/activity_diagram.md` matches the compiled graph (#399).
- Java, TypeScript and Kotlin calls are attributed to their enclosing function instead of `unknown`; calls in comments and strings are no longer counted (#399).
- Source files named in the task become the target files, and the callers of their methods are appended to the implementation prompt (#399).
- A missing project root reports an unavailable graph. Oversize, unparsable and unsupported source files are listed in `skipped_files` (#399).
- `analyze_project` returns `edge_counts`, the length of every list and the direct callers per method (#399).
- The `step1_call_graph_*` and quality gate keys are declared in FlowState, so they are no longer dropped (#399).

### Removed
- The Step 0 call graph snapshot node and its `step0_callgraph_*` state keys, which nothing read (#399).
- The Step 4 dependency resolution call, which received a dict instead of a graph and stored a result the state dropped (#399).
- `sdlc_engine/nodes/call_graph_analyzer.py`, an unused copy of `sdlc_engine/analysis/call_graph_analyzer.py` (#399).

## [2.7.11] - 2026-12-25

### Fixed
- The context management policy and README now say what happens: it is report only. Level 1 line-deduplicates the heads of SRS, README and `CLAUDE.md`, which reach no prompt, and nothing allocates, compacts, summarizes or blocks on context use (#397).
- No context percentage is recorded any more. It measured an unrelated session folder or the current directory, reading every text file there, and said nothing about Claude's context window. `context_percentage` and `context_threshold_exceeded` are removed from the state and the flow trace (#397).
- `context_monitor.py`, run by hand without a folder, reads the same sessions root as the pipeline instead of `~/.claude/logs/sessions`, and never falls back to the current directory (#397).
- The context loader's 70/85/95% messages, measured against a 10 MB memory guard, are removed (#397).
- `.env.example` no longer offers `MAX_CONTEXT_TOKENS`, which nothing read (#397).

## [2.7.10] - 2026-12-25

### Fixed
- The cost and token budget policy and README now say what happens: there are no spend caps, warnings, budget env vars, cost circuit breaker, turn cap or cost-based model routing, and `LLM_PROVIDER=auto` uses configured paid APIs before the `claude` CLI with no cap (#394).
- The policy and README say that `LLM_PROVIDER=claude_cli` alone does not avoid paid billing: the `claude` CLI is handed `ANTHROPIC_API_KEY`, from the environment or the engine's config file, and bills it (#394).
- The auto-fixer keeps every byte outside the line it edits. Before, a byte that was not UTF-8 was replaced and LF line endings became CRLF on Windows (#396).
- The `claude_cli` provider sends the whole prompt on stdin instead of cutting it at 10,000 characters and passing it as an argument. Large prompts now use correspondingly more of your quota (#394).
- Step 4 sends the orchestration prompt once when the system prompt and user message are identical (#394).
- The auto-fixer only rescans the files its first scan reported, reads them from the project folder whatever the current directory, no longer edits `eval`/`exec` lines, and warns which files it rewrote and which still have findings (#394).
- `step4_auto_fix_result` is a state field, so the fixer's outcome is no longer dropped (#394).
- The auto-fixer rewrites a hard-coded credential only when a top-level `import os` stands above it and `os` is bound no other way, and only on a line that is nothing but a string assigned to a credential name; otherwise it is reported. A call argument or a connection string that holds a password is no longer replaced whole. Before, the rewrite could leave a module raising `NameError`, and reading the file from the project folder made that happen from any directory (#394).
- The auto-fixer deletes an unused import only when the line imports that one name and nothing else in the current file mentions it. It no longer deletes other names on the same line, a line shifted into place by an earlier deletion, or the `import os` a credential rewrite has just started to use (#394).
- The hook system and human escalation policies no longer say that budget ceilings or spend limits are enforced (#394).
- A Python file that gains a UTF-8 byte order mark during Step 4 is now checked and fixed like any other, and keeps the mark. Before, its imports were not checked and every edit to it was refused or undone (#394).
- `.env.example` and the `help llm` text give the real `auto` provider order, with the paid APIs ahead of the `claude` CLI, and no longer say the CLI uses your subscription when `ANTHROPIC_API_KEY` is set (#394).

## [2.7.9] - 2026-12-25

### Fixed
- The session management policy and README now say what happens: nothing is restored, there is no project summary or SQLite ledger, finalize is manual, session folders are never archived, session state is split over several trees, and the in-engine store can lose records under concurrent runs. A run given no session ID reuses the last one, so pass `--session-id` to keep runs apart (#392).
- A run now links to the previous session of the same project across processes. The `PREVIOUS_SESSION_ID` environment variable, which only worked inside one process, is no longer used (#392).
- A session ID minted by the engine is marked `"synthetic": true` in `session.json` (#392).
- `sdlc_engine/mcp/session_mcp_server.py` starts as a script instead of failing with `ModuleNotFoundError` (#392).

## [2.7.8] - 2026-12-25

### Fixed
- The context reading policy and README now say what happens: Level 1 reads and caches `SRS`, `README` and `CLAUDE.md` but puts them into no prompt, and reading them before coding is advice that nothing enforces. The `AGENTS.md`, 800-line, parent-folder, `context-cache.json` and prompt-generator claims are removed (#390).
- `README.md` and `SRS.md` are chosen over other matches such as `README.de.md` or `SRS.docx`, in the loader and in the cache signature (#390).
- A context file that is not valid UTF-8 is decoded as cp1252 instead of silently losing characters. A UTF-8 byte order mark is dropped. An entry cached before the upgrade keeps the old text for up to 24 hours (#390).
- Context deduplication no longer removes lines from fenced code blocks (including those opened on a list item line; not those inside a `>` quote), `#` or underlined headings, table rows that start with `|`, short lines or repeats inside one file (#390).
- A context cache hit names the loaded files on stderr, as a fresh read does (#390).
- A project with no context files now gets a notice, and the `LEVEL_1_CONTEXT` trace entry lists the files loaded (#390).
- The unregistered context-read hook check is labelled inactive (#390).

---

## [2.7.7] - 2026-12-25

### Fixed
- The user preferences policy now says what the code does: it counts skill, agent and task-type words in recent sessions, and nothing applies the result. The track, load, apply, override and logging claims are removed, and README lists it under Level 1 without the persona, Hinglish and output-style claims (#388).
- The history count counts a session once however many files it has, and matches whole words only, so `latest`, `prefix` and `capital` no longer count. Negation is still not understood (#388).
- Loose files in the sessions root now have the same newest-25 cap as session folders (#388).
- `preference_tracker --update` replaces the stored counts instead of adding the fresh ones to them; `merge_preferences` is removed (#388).
- The tracker's command line is documented as `python -m`, reads the pipeline's sessions root by default, and reports a stored file that lacks its keys instead of raising `KeyError` (#388).
- `--show-stored` leaves out stored list entries that lack a name, count or score instead of raising `KeyError` (#388).
- Whole-word matching uses a substring test and a literal-first pattern, so a scan of large logs takes about as long as the plain substring search did (#388).
- The cross-project patterns policy no longer says that user preferences track or remember choices (#388).

---

## [2.7.6] - 2026-12-25

### Fixed
- Auto-fix diffs no longer overwrite each other: the file name now holds the file stem, microseconds and a random suffix (#385).
- A session log folder that cannot be created no longer crashes Level 0; the run warns and rewrites nothing (#385).
- The recovery prompt says that an unrecognised answer or end of input selects auto-fix, and warns when it does (#385).
- The recovery policy says what Ctrl-C does at the Level 0 prompts of `3-level-flow.py`: on Linux it ends the run with exit code 0 and nothing is fixed, on some systems only once Enter is pressed; on a Windows console the prompt stays open, the next answer is still obeyed and the run exits 0 afterwards (#385).
- The recovery policy and README now describe Level 0 recovery as it runs, including that `--dry-run` does not stop its rewrites; the lockfile, crashed-run and cache recovery claims are removed (#385).

---

## [2.7.5] - 2026-12-25

### Fixed
- Level 0 text-audit findings are now printed: one stderr warning per category with a count and up to 5 paths, and a warning when the 500-file cap leaves files unaudited. `unicode_check` is unchanged (#383).
- A prompt piped to the pipeline CLI is read as UTF-8, so non-ASCII text is no longer mis-decoded on Windows (#383).
- `ensure_utf8_console` no longer raises on a stream error, and no longer closes the buffer of a stream it cannot replace (#383).
- The Unicode policy now lists the hook and push-gate exceptions, says the audit runs only in the pipeline, that auto-fix is selected without a terminal, and that zero-width characters and Level 0 step logs are not recorded (#383).
- `task_auto_analyzer.py` now configures its console through `ensure_utf8_console` when run, instead of replacing the streams with strict writers on import (Windows) (#383).

---

## [2.7.4] - 2026-12-25

### Fixed
- A typographic quote that only closes a straight-quoted string is now warned about, with file and line, when it is on the line Python reports (a quote on a later line of a multi-line string is not warned about). `check_project` returns the warning; the file is not rewritten and the check does not fail (#381).
- The README and the encoding policy now say what the check does: `.py` files only, warning by default, and `encoding_check` set by the encoding node. The README Stage 0 gate now reads clean or reported (#381).
- Corrected stale docstrings and a comment on the Level 0 node order (#381).

---

## [2.7.3] - 2026-12-24

### Changed
- `import sdlc_engine` loads nothing else; compatibility aliases, subpackages and exports are imported on first use, so the `sdlc-tools` server no longer loads the pipeline or the LLM client (#377). An alias now appears in `sys.modules` only once something has imported it.
- The plugin pins `v2.7.3`.

### Fixed
- `nodes` and the GitHub integration load the pipeline package before their own modules, so the import cycle between them resolves whichever is imported first. The step wrappers no longer fall back to a stand-in step runner, which ran every step even in a dry run (#377).

### Known limitation
- A first start with an empty uv cache still downloads the dependencies and can exceed the client's startup limit of about 30 s. The plugin README says how to prepare the cache (#377 stays open).

---

## [2.7.2] - 2026-12-24

### Fixed
- `--invoked-by=plan` is read-only with or without `--dry-run`: no GitHub issue, Jira ticket, branch or commit, no Level 0 auto-fix, and no `.claude-graph/` or `flow-trace.json` in the project (#379).
- A failed issue or branch creation reports `ERROR` with the reason instead of `OK` (#379).
- A dry run no longer creates a Jira ticket when `ENABLE_JIRA=1`.

---

## [2.7.1] - 2026-12-24

### Changed
- The Level 0 Windows path check and its comment auto-fix run on every platform, not only Windows (#375).
- Drive paths written with forward slashes are warnings. Warnings are logged and returned by the `check_project` MCP tool.

### Fixed
- A backslash eaten by an escape on a drive letter other than C, D, E and G reads like ordinary text, so it is only a warning and never fails the check.
- A comment such as `# C:\tmp,sep='\t'` is reported instead of rewritten: a backslash after a quote, comma, semicolon, equals sign or opening bracket is not taken as a separator.
- The recovery policy no longer says the path auto-fix is a regex replace; it rewrites comments only.
- The path check error mentions truncation when violations also exist.
- The auto-fix keeps file permissions on Linux and macOS.
- Windows path policy and README describe what the check and auto-fix do.

---

## [2.7.0] - 2026-12-23

### Added
- `sdlc-tools` plugin: an MCP server with pre-flight check and fix, impact analysis and skill search for the current Claude Code session. No LLM calls and no API key (#373).

---

## [2.6.1] - 2026-12-23

### Fixed
- Pipeline crashed at Step 1 on a wrong import; other stale imports, failed-step reporting, skipped-review reporting and the execution log table (#369).
- Session logs go under the logs root, and a fresh machine no longer writes runtime data into the installed package.

---

## [2.6.0] - 2026-12-23

### Added
- Level 0 escalation gate (#368): unresolved pre-flight problems are listed; a terminal run asks to continue or abort, a headless run continues, and `SDLC_STRICT_PREFLIGHT=1` stops it with exit code 1.

### Fixed
- A comment tail such as `C:\tmp,or\t` is reported instead of rewritten.

---

## [2.5.1] - 2026-12-23

### Fixed
- `session_id`, `user_message` and the other keep-first state fields reached graph nodes empty (#365), so Level 0 rewrote files without a backup.
- Level 0 no longer restores an older backup over later edits, reports unfinished fixes as success, retries a pass that changes nothing, or stays silent in headless runs. A failed pre-flight now yields `PARTIAL`.
- `3-level-flow.py` accepts `--project PATH` and stops on a missing directory instead of using the current one.
- With `langgraph-checkpoint-sqlite` installed the compiled graph crashed on first use (context manager passed as the checkpointer).
- Comment paths followed by other backslash text are reported, unreadable files fail the path check, `path-ok` works in unparseable files, and the encoding report names the right character.

---

## [2.5.0] - 2026-12-23

### Fixed
- Encoding auto-fix can no longer change what a program does (#363, policy v3.0.0): ZWNJ identifiers are not merged, smart quotes are not converted, test files are not touched, double BOMs are fixed, partly scanned projects fail, and manual-only findings are not retried.

### Changed
- The compiler decides which character is a defect. The auto-fix now changes only BOMs and blocking non-breaking spaces; everything else is reported.

---

## [2.4.0] - 2026-12-23

### Changed
- Windows path auto-fix rewrites comments only (#360, policy v3.0.0). Every path in a code string is reported with file, line and reason, and is never changed.

---

## [2.3.0] - 2026-12-23

### Fixed
- Windows path check and auto-fix rebuilt on one whole-literal analyser (#358): no partial conversions, BOM and CRLF preserved, `bytes` and split literals handled, regex-like values no longer rewritten, truncated scans fail instead of passing.

### Changed
- Paths embedded in longer strings, value-sensitive literals, f-strings and unparseable files are reported instead of rewritten; test files only warn; `path-ok` exempts a line. Manual-only findings are not retried.

---

## [2.2.2] - 2026-12-23

### Fixed
- KG catalogue counts in tests re-measured against claude-global-library 29.149.0, and a dead link removed from the testing guide (#356).

---

## [2.2.1] - 2026-12-23

### Fixed
- CI is green again (#354): stale `langgraph_engine`/`src` paths, fixed LLM HTTP timeouts (now unbounded by default per ADR-016; `OLLAMA_PROBE_TIMEOUT` opts in for the probe), legacy `CLAUDE_GITHUB_OWNER` injection, and test paths.

### Changed
- `AGENTS.md` moved to `docs/`.

### Removed
- The three policy-audit gates and two of their test files, which verified sprint reports built on deleted documents.

---

## [2.2.0] - 2026-12-23

### Added
- Single console bootstrap (`sdlc_engine/console_bootstrap.py`) and report-only text-integrity audit with seven state keys (#352).

### Changed
- Unicode policy elevated to v2.1.0. Level 0 order is now Windows path, encoding, unicode; retries restart at the first node.
- Nine console reconfiguration sites delegate to the single bootstrap, using `backslashreplace`.

### Fixed
- The Level 0 auto-fixer could modify files outside the project root or replace symlinks. Such targets are now refused and reported.

---

## [2.1.1] - 2026-11-10

### Changed
- **Redesigned End-to-End Workflow in README.md with deep policy-governed architecture.** Upgraded the high-level workflow diagram to an expanded, high-contrast flowchart featuring feedback loops (SonarQube debt healing, test regressions, budget guards) and added an exhaustive 10-stage lifecycle guide mapping each execution phase directly to the 47 governing policies in `policies/` with verified link integrity, clean GitHub rendering, and consistent telemetry port mappings (Prometheus 9090, health/readiness 8080). (#338)

- Bumped from 2.1.0 to 2.1.1

## [Unreleased]

### Added
- **6 enterprise governance policies authored via Claude Global Library specialists.** Added `security-and-secrets-policy.md`, `database-migration-policy.md`, `cost-and-token-budget-policy.md`, `license-compliance-policy.md`, `human-in-the-loop-escalation-policy.md`, and `performance-benchmark-policy.md` incorporating 10/10 bulletproof production guardrails (cross-platform LF/forward-slash rules, headless CI deterministic aborts, and 3-iteration auto-fix convergence limits). (#337)

### Changed
- **Policy corpus refined and consolidated (47 policies total).** Consolidated `tool-usage-optimization-policy.md` into `tool-optimization-policy.md` (eliminating duplicate), reframed `proactive-consultation-policy.md` into active Automated Risk Evaluation Policy, modernized `hook-system-policy.md` to Universal Pipeline Execution Lifecycle Policy, and updated `README.md` tables across 7 functional domains. (#337)
- **Fixed color contrast and text readability in README Mermaid diagrams.** Upgraded node containers to high-contrast dark-slate cards (`#1e293b`) with crisp pure-white text (`#ffffff`, WCAG AAA compliant) and vibrant 2px semantic borders across both the Zero-Debt Architecture and End-to-End Workflow flowcharts. (#336)
- **Documented all 42 SDLC governance policies with practical examples in README.md.** Added comprehensive tables across 7 functional domains with relative file links, core behavioral rules, and concrete real-world developer scenarios for each policy, and updated directory structure. (#335)
- **Genuine policy specifications relocated to dedicated `policies/` directory (42 files).** Moved all 42 genuine policy specifications into `policies/` for unified governance and clean structure, while strictly keeping historical reports, bug fix logs, and architectural flow diagrams decoupled in their respective categories. (#334)
- **Architectural UML diagrams moved to dedicated `uml/` directory (19 files).** Relocated all pure visual architectural UML diagram markdown files into `uml/` and updated `.gitignore` to track `uml/` while keeping audit reports (`mermaid_generation_report.md`, `drawio_generation_report.md`, `callgraph_coverage_probe.md`) and `.drawio` artifacts cleanly decoupled. (#333)
- **README reframed as Universal AI-Native Zero-Debt SDLC Framework.** Transformed documentation to highlight the 10-phase engineering lifecycle, continuous SonarQube debt auto-remediation, extensible quality tooling, multi-model execution (Claude, OpenAI, Gemini, Ollama), and multi-runner modalities (CLI, Docker, K8s, CI/CD, plugin). (#332)
- **Comprehensive sweep to `ai-native-sdlc-engine`.** Updated all 66 markdown documentation files, `setup.py`, `pyproject.toml`, Docker configuration, Kubernetes manifests, shell/batch scripts, and python modules to use `ai-native-sdlc-engine` / `AI-Native SDLC Engine` branding and URLs. (#331)
- **Docker configuration files moved to `docker/`.** Moved `Dockerfile`, `docker-compose.yml`, and `.dockerignore` into a dedicated `docker/` directory, updating the build context paths to maintain clean root packaging. (#329)
- **Markdown documentation consolidated to root (196 files).** All markdown documentation and diagram files previously scattered across `docs/`, `uml/`, and `plugin/` were moved directly into the repository root to streamline project packaging and navigation. (#326)
- **Plugin id renamed `claude-workflow-engine` to `ai-native-sdlc-engine`** to match the repository rename. Slash commands are now `/ai-native-sdlc-engine:*`; reinstall via `/plugin` (marketplace update, install the new id, uninstall the old one). Broader text references in docs, scripts and `setup.py` are a separate sweep. (#325)

### Removed
- **Obsolete legacy v1 design & migration files (8 files).** Cleaned up outdated design blueprints, stubs, review checkpoints, and migration runbooks (`v1.14.0-*`, `v1.18.0-*`, `hld-v1.20.0-superseded.md`, `migration-v1.21.5-to-v2.0.0.md`) whose contents are already permanently captured in `CHANGELOG.md` and active v2 specifications. (#330)
- **`plugin/snapshot/` and empty directories.** Cleaned up 508 duplicate `agent.md` files and redundant knowledge graph snapshots in `plugin/snapshot/` (authoritative source of truth is `claude-global-library`). Removed empty `.benchmarks/` and `data/` directories to maintain clean packaging. (#327, #328)
- **`docs/standards/` (52 files).** It duplicated the Claude rules in `~/.claude/rules/` and had drifted: 8 files were older than the live rules, and 6 existed only in the repo. The 6 repo-only files (java, csharp, django, flask, spring-boot, TOOL-OPTIMIZATION) moved to `~/.claude/rules/` with `paths:` frontmatter. `load_framework_standards()` and `load_language_standards()` in `standards/selector.py` now read `~/.claude/rules/`, and `TestRuleFilePaths` reads it too, skipping where it is not installed. (#320)

## [2.1.0] - 2026-08-07

**Step 1 emits its prompt instead of executing it, and three things that were only
documented became things that are also checked.** The engine runs inside a hook
subprocess, so it cannot act in the session it is serving -- it can only hand that
session something to run. Phase 2's TODO decomposition and per-TODO agent execution
re-derived work the master template already specifies, and did so fail-silently, so
both are gone along with the three scripts behind them.

MINOR rather than MAJOR: every removal below was verified to have no caller or
reader before it was made, and `runtime_verification`'s two dropped exports had no
consumer outside their own tests. It is not the v2.0.0 situation, where every
installation was affected and none upgraded silently.

The through-line of the release is that **enforcement beats audit**. The audit that
scheduled this work missed a doc-count gap of 99 files, a flag promised in five
documents and implemented in none, and two documentation fixes that survived only
inside an orphaned package. Tests found all four.

### Added

- **Step 1 now verifies the orchestration prompt it emits.** `verify_orchestration_prompt()` existed, was exported and had four unit tests, and was called by nothing; it is now wired in at the point the prompt is stored, and its findings are recorded on `orchestrator_result["prompt_warnings"]` and logged. The gap it closes is narrow and specific: both degraded paths in the node already log (an `ERROR` from prompt-gen, and an empty response), so this is not for those. It is for a response that is **non-empty and therefore silent** but not a usable prompt — a truncated template, the wrong file, a stub — which until now was indistinguishable from a good one. Warnings are never fatal: `STEP1_CONTRACT` documents the short raw-task fallback as a legitimate degraded path, and it trips both checks by design, so failing here would convert a recoverable run into a dead one.

### Removed

- **`langgraph_engine/helper_nodes/` is deleted** (5 modules, 538 lines). All nine of its public node functions were also defined in `orchestrator.py`, which is the module the graph actually wires, and nothing imported the package -- it was an extraction that was started and never completed. Two documentation corrections existed **only** in the orphaned copy and were ported to `orchestrator.py` before the deletion rather than discarded with it: `save_workflow_memory`'s comment named `~/.claude/memory/sessions/` while its code writes to `memory/logs/sessions/`, and `optimize_context_after_level1` still said "Level 3" in three places, a level that stopped existing in the `06b0463` rename. The live module had the stale text in both cases.

- **Step 1 no longer decomposes or executes the prompt it emits** (fb7bbaa). Phase 2 ran `todo_decomposer` to split the orchestration prompt into a TODO list and `orchestrator_agent_caller` once per TODO, each a nested `claude -p` subprocess. Both re-derived work that belongs elsewhere: the master template's STEP 13 already produces the MULTI-AGENT PROMPT BUNDLE, and the node runs inside a hook subprocess, so it cannot execute in the session it is serving -- it can only hand that session something to run. `orchestrator_result` now records what was emitted (`mode`, `prompt_chars`, `template_source`, `library_version`) rather than what was executed. An empty dict would have satisfied the contracts equally well, but `flow_trace_converter` and `decision_explainer` both read the field to build reports, and handing them a hollow value to keep a postcondition green is how a trace starts lying about what happened.
- **The three Step 1 Phase 2 scripts are deleted** (c1d1d47): `todo_decomposer.py`, `todo_executor.py`, `orchestrator_agent_caller.py`, together with `tests/test_todo_decomposition.py` (27 tests, which imported them directly and covered nothing else). They had no caller after fb7bbaa. Dead code that still looks live is worse than absent code -- the next reader would have found three plausible scripts describing an execution model the pipeline no longer has.
- **Four FlowState fields dropped** (e59a271): `todo_list`, `todo_results`, `completed_todos`, `current_todo_index`. With the scripts gone they had neither a writer nor a reader anywhere in the engine. `completed_todos` additionally declared an `_merge_lists` parallel-write reducer for a value no node produces.
- **`ORCHESTRATOR_CONTRACT` and `verify_orchestrator_result()` retired** (94cbaf7), along with `_MIN_RESULT_LEN` and `_ERROR_PREFIXES`, which existed solely for the latter. The contract is also removed from `NODE_CONTRACT_REGISTRY`: a registry is a `node_name -> contract` lookup, so it was offering a contract under a key nothing can produce. `verify_orchestration_prompt()` is kept -- it has no production caller either, but unlike its sibling it encodes a true contract.

### Fixed

- **`FORCE_GRAPH_REBUILD` now exists in code, not only in documentation.** The variable was described in five files -- `CLAUDE.md`, `ADR-002`, the deployment guide, `RUNBOOK_STALE_GRAPH.md` and the troubleshooting guide -- and read by nothing, since `a43595b` (2026-03-28). RUNBOOK Option B tells an operator to `export FORCE_GRAPH_REBUILD=1` while recovering from a stale-graph incident, and that command did nothing. It is now honoured by `refresh_call_graph_if_stale()`, which rebuilds unconditionally when it is `1`. This matters for the exact case ADR-002 names as its own risk and the stale flag cannot cover: when `call_graph_stale` is never set because the node that sets it crashed, the guard cannot fire and Step 5 reviews an outdated snapshot in silence — with no in-state signal for an operator to correct, so the override must come from outside the state. Implementing it made the ADR, the deployment guide and the troubleshooting guide true as written; none needed editing.
- **`RUNBOOK_STALE_GRAPH.md` Option A described behaviour the flag never had.** It implied that `FORCE_GRAPH_REBUILD=0` disabled stale-based rebuilding and that unsetting it re-enabled it. Stale rebuilding is driven by the `call_graph_stale` state flag and no environment variable; the override only ever *adds* a rebuild. Corrected, and pinned by a test so the wording cannot drift back.
- **`CLAUDE.md` documented the wrong default for `ENABLE_CI`.** The table said `false`; `ci.yml` reads `vars.ENABLE_CI` and falls back to `true`, so CI runs unless explicitly disabled. The row now also records that it is a repository variable rather than a process environment variable, which is why it behaves unlike every other flag in that table.

- **A dormant runtime-contract bug that predated this work** (fb7bbaa, 6982930). The `step0 -> step8` transition guard declared `orchestrator_result` as a `str` of at least 50 characters; the node has always written a `dict`, and `node_contracts.py` described it correctly as a dict -- so the two disagreed with each other and one disagreed with reality. It never fired only because `ENABLE_RUNTIME_VERIFICATION` defaults to `0`, which means the first operator to enable verification would have hit a failure that had nothing to do with their change. `verify_orchestrator_result()` carried the same `str` premise and is removed above.
- **A guard test that was pinning the bug rather than the behaviour** (6982930). `test_guard_step1_to_step2_pass` fed the guard a 60-character string -- exactly what the wrong spec asked for -- so it would have stayed green no matter how wrong the spec became. A positive test alone cannot detect a wrong type, because it builds its input from the same mistaken premise. Paired with a negative case asserting that a `str` `orchestrator_result` is reported as a violation, verified capable of failing by reverting the spec and watching it go red.
- **Step 1 Phase 2 no longer claims success it did not have** (e0d9372). `call_execution_script` reports failure as a status dict rather than raising, so the `try/except` meant to catch a failing decomposer could not fire and its warning never logged. Every script-level failure fell through to an empty TODO list with no diagnostic, after which the result was written with a hardcoded `"success": True` -- a decomposer that never ran was indistinguishable from a task with nothing to do.

### Changed

- **Live documentation now describes the emit-only Step 1** (7ed4a0d and this batch): the pipeline flow and Key Components table in `CLAUDE.md`, the Mermaid diagram and directory tree in `README.md`, and the Step 1 node in `docs/architecture/PIPELINE_ARCHITECTURE.md`. `CLAUDE.md` also stopped advertising `STEP1_PROMPT_GEN_TIMEOUT` and `STEP1_TODO_DECOMPOSER_TIMEOUT`, which ADR-016 retired from the code. Point-in-time records under `docs/phase-*/`, `docs/reports/` and `docs/releases/` still name the deleted files and are deliberately left alone -- rewriting them would falsify the history rather than correct it.
- **The forked orchestration template is deleted** (0eceeae, 7ed4a0d). Step 1 resolves `ORCHESTRATION_TEMPLATE.md` from `claude-global-library` through the 3-tier resolver, with no fallback: a missing library aborts the step rather than degrading. `templates/orchestration_system_prompt.txt` was a 198-line fork missing nine of the master's steps, STEP 7's mandatory anti-hallucination layer among them.
- **NFR-2's ADR-016 site enumeration is split rather than trimmed** (c1d1d47). Three of the five named files were deleted, which would have failed `test_the_named_adr_016_sites_no_longer_carry_a_fixed_timeout` on `unreadable`. The names are kept: surviving files are still scanned for fixed timeouts, retired ones are asserted absent, so a retired file reappearing fails just as a surviving file regressing would.
- **The `sdlc_pipeline` call-graph canary floor moves 45 -> 44 -> 41** (59f2a41, c1d1d47), matching the templates purge and this deletion. Lowering a canary is normally how a regression gets buried; it is safe here only because completeness is proven independently by `test_canary_symmetric_difference_is_empty`, which compares the analysed set against a live enumeration of the tree.

## [2.0.0] - 2026-08-04

**The hooks are gone.** `PreToolUse`, `PostToolUse` and `UserPromptSubmit` are no longer
registered in the user-scope `settings.json`, and pipeline execution now requires an explicit
`--invoked-by=<command>` declaration naming one of six commands. A session in which no command
is invoked runs no engine code and enforces nothing. Every existing v1.x installation is
affected and none upgrades silently, which is what makes this MAJOR rather than MINOR.
`docs/guides/migration-v1.21.5-to-v2.0.0.md` is the runbook.

Reconstructed from the 67 commits in `873db04..00c31f8` (260 files, +76,680/-2,025). No
`[Unreleased]` section accumulated while the sprint ran, so this entry was rebuilt from commit
history rather than from in-flight notes; that gap is the reason the empty `[Unreleased]`
heading above now exists.

### BREAKING CHANGES

- **The three enforcement hooks are deleted from the live user-scope settings** (2e371f6). `PreToolUse`, `PostToolUse` and `UserPromptSubmit` are gone; `Stop` and `Notification` are retained and were proved byte-identical by comparing canonical-JSON digests of the entries rather than their mere presence. Verified at this release: the `hooks` object holds exactly `Stop` and `Notification`. The deletion was ordered behind a precondition -- the replacement push gate was registered and proved reachable by completing a real `tools/call` first -- because deleting `PreToolUse` while the MCP-side gate existed only in the repository and not on the machine would have left no push gate at all, reopening the bypass that `1bb4303` closed. `UserPromptSubmit` was removed by owner ruling; neither issue's written criteria called for it.
- **Pipeline execution is gated on an explicit declaration** (2e371f6, `scripts/pipeline_invocation.py`). `scripts/3-level-flow.py` refuses to run unless `--invoked-by=<command>` names one of `plan`, `implement`, `review`, `document`, `release` or `run-pipeline`. The declaration is a command-line argument and deliberately not an environment variable: the engine spawns `claude` CLI subprocesses and every one of them would inherit a variable, making an authorization nobody granted. There is no escape hatch, no filename exemption and no opt-out flag. An absent declaration exits 0 (nobody asked for a run); a declaration that was attempted with the wrong name exits 2 (a typo that would otherwise silently cost a whole run).
- **Enforcement is no longer automatic** (ADR-006, 7173bda). Nothing is enforced on a session where no command is invoked. This is the intended trade-off of the hook-free design, not a regression, and it is the change a v1.x user will notice first.
- **The plugin bundles zero hooks and zero MCP servers** (ADR-010, ADR-019; 902d1d0). Installing the plugin adds commands, agents and skills only. No MCP-backed capability exists until `register-mcp` is run, so an enabled-but-uninvoked plugin contributes no processes to a session.

### Added

- **Installable plugin** (902d1d0) -- `.claude-plugin/marketplace.json` catalog plus a `plugin/` tree carrying ten commands: the six pipeline entry points above, plus `about`, `doctor`, `register-mcp` and `unregister-mcp`.
- **`register-mcp` and `unregister-mcp`** (d4a06dc) -- opt-in MCP registration written by merge-against-fresh-read, with `unregister-mcp` refusing by default when `PreToolUse` is absent, since that combination leaves a machine with no local push gate at all.
- **ADR-020 three-layer push-gate control** (88bb5e9) -- prevention on the one path the plugin owns, detection on the manual-edit path that has no interception point, and a corrected refusal message that had been stating something false.
- **The push gate as an MCP tool, and six explicit entry points** (0900fff) -- the FR-23 replacement for the deleted `PreToolUse` gate.
- **`assert_push_gate_reachable` CI assertion** (f893fd2) -- the third and last R-1 precondition, in a workflow that declares no path filters so a docs-only commit cannot skip the sequencing gate it protects.
- **Eight verification gates**, all wired into CI: `verify_policy_audit_matrix`, `verify_policy_orphan_dispositions`, `verify_policy_capability_dispositions`, `verify_open_encoding`, `verify_home_paths`, `verify_no_fixed_timeouts`, `verify_plugin_conformance` and `verify_push_gate_reachable` (5e287ff, 918561c, b9b8128, 6aab1fc, 7d324bb, 7c98147, 7edba10, 115d827, f893fd2). The plugin-conformance workflow runs both a negative control (it plants a hooks artefact and fails the build if the gate accepts it) and a specificity control (it fails if the gate rejects content violating nothing).
- **NFR-11 install / invoke / uninstall lifecycle tests** (e9f7059) and a ledger-driven uninstall residue attribution (c0e1c0a), with the by-hand cleanup procedure in `docs/guides/uninstall-residue.md` (7c98147).
- **Knowledge-graph-driven agent and skill selection** (92053ff, 90e6125) -- selection with no hardcoded names, plus a degraded-outcome path and FR-23 explainability.
- **Model-fallback tier escalation** (32febbc) -- escalates on rate-limit errors only, never as a preference switch.
- **Per-component process-count measurement harness** for NFR-1 (28cd530).
- **The v2.0.0 document set** -- PRD v2 and product sequencing (7699e89), the Phase 1 HLD (bee6135), the Phase 2 delta HLD and consensus record (d5b575f), the review index (6141d93), the sprint plan and 37 issue drafts (7b29820), and `SRS.md` appended with FR-10..FR-38 and NFR-7..NFR-12 (6df37d9).

### Changed

- **The checkpoint durability contract is stated rather than assumed** (463451e), alongside a census of what the retained `Stop` hook actually does.
- **Fixed pipeline timeouts replaced** (115d827). The v1.20 step renumbering had silently voided the per-step timeout table: it was keyed on the pre-v1.20 numbering, the live wrapped steps intersected it at exactly one entry, and a test was pinning the stale table and passing.
- **Every home-directory occurrence classified, and the 33 code sites remediated** (7edba10), under a gate that now keeps them out.

### Removed

- **Generated UML and draw.io diagrams are no longer tracked** (ddd40ec) -- 13 `.drawio` files, per `rules/45` section 2, which requires both output directories to be gitignored.
- **Seven dead `Stop`-hook references retired** (115d827).

### Fixed

- **CallGraph bound builtin-named calls to same-named project methods** (43083ee), and both binding truncation caps were lifted with runtime proof (135b4f1).
- **The Level 0 auto-fix corrupted the source it was scanning** (557a025), and the preflight guard failed on its own test fixtures because it classified drive paths without regard to the enclosing node (7ee370a).
- **Version strings had drifted from `VERSION` again** (1919bdb).
- **Fifty rotted citations re-anchored** across the phase artifacts (0691ec1), plus a premise-staleness sweep of batches B-H (78f398f) -- a class of defect where a document's line references still resolve but no longer point at what they claim.

### Known issues carried into this release

- **`scripts/settings-config.json` still registers all three deleted hooks** (REVIEW-INDEX 46; re-verified at this release: its `hooks` object holds `PreToolUse`, `PostToolUse`, `UserPromptSubmit` and `Stop`). It is the template a machine's `settings.json` is bootstrapped from, so a fresh setup re-creates exactly what this release removed. No gate catches it. The migration guide names this explicitly.
- **The durable checkpointer does not exist at runtime** (REVIEW-INDEX 42; re-verified: `langgraph.checkpoint.sqlite` and `langgraph_checkpoint_sqlite` both raise `ModuleNotFoundError`, while `requirements.txt:31` declares `langgraph-checkpoint-sqlite>=1.0.0`). Requesting a durable checkpointer silently returns an in-memory one.
- **The retained `Stop` hook attempts a pull request on every response turn** (REVIEW-INDEX 40, escalated then partly de-escalated by REVIEW-INDEX 45). Two independent conditions currently stand between it and doing so. Restoring either missing import without first revisiting the trigger conditions would make it open real PRs unprompted, once per turn, on any feature branch.
- **The three ADR-009b policy deletions did not ship.** `docs/phase-2-validation/hld_v2.md` section 10 names them as "the irreversible part of v2.0.0" (1,864 lines). Measured across `873db04..00c31f8`, the only deletions in this release are the 13 generated diagram files above; `policies/` and `docs/policies/` are byte-unchanged. The migration this release actually ships therefore has no irreversible step of that kind.
## [1.21.5] - 2026-07-31

### Changed

- **`docs/` was 160 files in one flat directory, so nothing indicated what any document was.** Standards, pipeline policies, ADRs, runbooks, one-off audit reports, per-release design notes and the GitHub community files all sat side by side at `docs/*.md`. They are now segregated into nine folders -- `standards/` (52), `policies/` (46), `architecture/` (17), `reports/` (20), `guides/` (14), `releases/` (6), `contributing/` (5), plus the pre-existing `api/` and `phase-1-architecture/`. Classification used an objective signal wherever one existed rather than name-guessing: a file whose name also appears in `~/.claude/rules/` is a standard and one that appears in `~/.claude/policies/` is a policy, which covered 98 of the 160. Every move went through `git mv`, so history follows the files. `docs/README.md` is a new index naming what each folder holds and why.

### Fixed

- **`load_framework_standards()` and `load_language_standards()` would have stopped resolving any bundled standard.** Both build their path as `<repo>/docs/<filename>` at runtime, so the segregation above silently emptied the framework tier (flask, django, spring-boot) and the entire language tier (all six languages `detect_project_type()` recognises). Runtime-assembled paths are invisible to a grep for `docs/<file>.md`, which is how the first reference sweep missed them. Both now read `docs/standards/`, verified by loading all nine bundled documents.
- **`_bump_version_and_changelog()` wrote to `docs/CHANGELOG-SYSTEM.md`, a file that has never existed in this repo.** The function exists to enforce the version-release-policy rule that every code push updates VERSION and CHANGELOG; instead it took the `else` branch on every run and logged "No CHANGELOG file found - skipping changelog update", so the enforcement had never once fired. It now targets the root `CHANGELOG.md` that rules/11 designates as canonical, emits a proper `## [X.Y.Z] - DATE` / `### Changed` section instead of a bare bullet, and stages the file it actually writes.
- **Four intra-`docs/` cross-links were already broken before this change** and are repaired now that link paths were being touched anyway: `TESTING_GUIDE.md` and `TESTING_SUMMARY.md` both pointed at a `CODE_QUALITY_REPORT.md` that does not exist, `TESTING_SUMMARY.md` linked `docs/TESTING_GUIDE.md` from inside `docs/` (resolving to `docs/docs/`), and `noqa-audit-todo.md` linked `../CONTRIBUTING.md` at the root when that file lives under `docs/`.
- **Nine GitHub-relative links (`../../issues`, `../../discussions`, `../../issues/212`-`217`) broke further when their files moved one level deeper.** They now use absolute repository URLs, which no directory depth can invalidate.
- **`CLAUDE.md` documented a root `rules/` directory holding "46 coding standard definitions".** No such directory exists in this repository -- zero files tracked, nothing on disk. The rules live in `~/.claude/rules/`, and the repo's readable copies are what now sits in `docs/standards/`. The Directory Layout section describes the real `docs/` tree instead.
- `README.md`'s 15 documentation links and `scripts/setup/setup_wizard.py`'s two references were repointed to the new locations. A full audit of every relative link in all 165 tracked Markdown files now reports zero unresolved targets.

## [1.21.4] - 2026-07-30

### Fixed

- **`rules/44`, `rules/45` and `rules/46` all named a package that no longer exists** -- each claims to drive a specific module ("this rule replaces hardcoded logic in ..."), and all three pointed at `langgraph_engine/level3_execution/`, renamed to `sdlc_pipeline` in v1.20. `rules/46` also routed Step 13 through `level3_execution/routing.py`, now `routing/sdlc_pipeline_routes.py`. A rule naming a module nobody can find is indistinguishable from a rule nobody implements, which is exactly how the SRS divergence in #252 went unnoticed. Every method name the three rules cite was checked and is correct; only the package path had drifted. Corrected in both copies -- the repo's `docs/` and the global `~/.claude/rules/` -- which were byte-identical before and remain so. A test now scans every rule copy for `langgraph_engine/...` references and fails when one names a path that does not exist.

---

## [1.21.3] - 2026-07-30

### Fixed

- **`rules/11`, `rules/44` and the SRS implementation described three different documents** (#252) -- both rules mandate the same numbered structure (`## 1. Purpose` ... `## 6. Change Log`) and `rules/11` states its checks block at the pre-tool gate, but **zero of those eight sections existed** in `SRS.md`. The code emitted and consumed `## Functional Requirements` / `### FR-N` instead, and `documentation_manager` located its insertion point with `existing.find("## Non-Functional Requirements")` -- matching the generator, not the rule. Since the two rules agree with each other and only the code diverged, the rules win: `SRS.md` is restructured to the mandated layout, the generator template emits it so fresh projects comply from birth, and the manager finds either spelling so pre-numbering documents still work.
- **`_update_srs` wrote every entry as the literal `FR-NEW` and never touched the Change Log** -- `rules/44` section 4 requires a numbered `**FR-{n}:**` entry with Priority/Source/Added plus one Change Log row per update. Repeated runs previously produced a document full of indistinguishable `FR-NEW` blocks. It now computes the next unused number, inserts into section 3.1, and appends the row, creating the table if absent per section 5.
- **Three claims in `SRS.md` that the working tree contradicted** -- "Session management with TOON compression" (the `toons`/`toon_schema` modules were deleted in v1.15.2; every remaining mention in the code is a removal note), `**Key Module:** pipeline_builder.py` with a `PipelineBuilder().add_level_minus1()` sample (the file is gone and no such symbol exists; `orchestrator.create_flow_graph` is the single factory), and hook entry points listed under `scripts/` (they live in `hooks/`). The restructure preserved every other line: a diff of body content shows exactly these five lines removed and all 15 FR/NFR headings intact.

---

## [1.21.2] - 2026-07-30

### Fixed

- **`git commit && git push` bypassed the VERSION rule entirely** -- a hole in the gate added earlier today, spotted when one of my own pushes sailed through a branch that changed no VERSION. Self-committing commands are exempt from the gates because a PreToolUse hook can only see the state before the command runs, but applying that exemption to the version rule meant the most common push shape never had to satisfy it. The clean-tree rule still stands down (the command is about to make the tree clean); the version rule instead widens its view to the branch's commits *plus* the changes the pending commit will carry, so a staged VERSION bump satisfies it and a branch that bumps nothing is still refused.
- **The SRS was generated somewhere nothing reads it** -- `DocumentationGenerator` created the SRS at `docs/SYSTEM_REQUIREMENTS_SPECIFICATION.md`, a path that exists nowhere in this repo, while `documentation_manager` reads the project-root `SRS.md` and both `rules/11` (permitted root documentation files) and `rules/44` (SRS lifecycle: "Create `SRS.md` at project root") place it at the root. Since the generator creates the file when absent, a fresh project got one SRS written into `docs/` that nothing ever read, while the root `SRS.md` the manager later appends FR entries and Change Log rows to was never generated at all -- two half-documents instead of one. The generator now targets root `SRS.md`, and a test asserts it stays in step with the first entry of the manager's `_SRS_ALTERNATES`.

---

## [1.21.1] - 2026-07-30

### Fixed

- **The push gates could not block a push, and fired on commands that merely mentioned one** (#249) -- `[BLOCKED L3.10]` and `[BLOCKED L3.11]` ran from the PostToolUse tracker, which fires *after* the tool completes: the push had already reached the remote by the time the gate printed that it was blocked. Four defects in total. (1) Wrong hook event, so nothing was ever prevented. (2) Detection was `"git push" in command`, so a grep for that string, an `echo`, or a commit message mentioning it all tripped the gate -- observed repeatedly on read-only greps during this work. (3) The VERSION question was answered from a session-wide list of every edited file, which spanned repositories and included scratchpad paths. (4) On a multi-commit branch the answer changed per push, so a follow-up commit re-reported a violation the branch already satisfied. Both rules now live in `hooks/pre_tool_enforcer/policies/push_gate.py` on PreToolUse, where a non-zero result actually stops the push. The command is tokenized and a git invocation is only recognized at the command position (`cd X && git push`, `git -C X push`, `VAR=1 git push`, `sudo git push` all handled; `--dry-run` / `--delete` exempt). VERSION is checked against the branch's merge base so one bump covers every push on the branch, and the clean-tree rule is scoped to the repository being pushed and ignores untracked files so coverage artifacts cannot block. Every check fails open, and the VERSION rule only applies to a repo that actually tracks a VERSION file -- only 4 of the 25 repos in this workspace do, so without that guard the gate would have blocked every push in the other 21 permanently, with nothing to bump to satisfy it. A command that commits before pushing is exempt from both rules: PreToolUse can only see the state before the command runs, so a chained `git commit && git push` looked dirty and version-less at gate time and produced a block the user could not act on -- committing first is exactly what they had already written. Four bugs of my own were caught, the last one by the gate blocking a real push of mine: a porcelain-prefix slice truncated the first reported path by a character, and `shlex.split(posix=True)` ate the backslashes in Windows paths so `git -C C:\path
epo push` resolved to nothing and silently allowed the push.
- **`scripts/tools/sync-version.py` never propagated anything, and any argument became the project version** (#248) -- three defects, all silent. `PROJECT_ROOT` was `Path(__file__).resolve().parent.parent`, which resolves to `scripts/` rather than the repo root, so `VERSION_FILE` pointed at a non-existent `scripts/VERSION` and every markdown target reported `[SKIP] not found` while the run still exited 0. `argv[1]` was written straight into VERSION with no validation, so `sync-version.py --help` set the version to the literal string `--help` and left a stray `scripts/VERSION` behind. Targets were rewritten with `Path.write_text`, which on Windows converts the committed LF files to CRLF and turns a two-line bump into a whole-file diff. Now: root resolved three parents up, real `argparse` with semver validation that rejects before touching any file, byte-preserving writes, a missing target fails the run instead of being skipped, and the stale `docs/SYSTEM_REQUIREMENTS_SPECIFICATION.md` target replaced with the root `SRS.md` that actually exists.
- **`scripts/tools/release.py` had the identical `parent.parent` root bug**, so it read a non-existent `scripts/VERSION` (reporting the current version as `0.0.0`) and looked for `scripts/CHANGELOG.md`.
- **`locked_json_update` raced instead of skipping when its lock was unavailable** -- `FileLock` fails open after a 5-second timeout so a lock problem can never break a tool call, but the read-modify-write then proceeded unlocked, which is exactly what produced the original `flow-trace.corrupt-*` archives. Surfaced as a flaky assertion in the new concurrency test: it passed in isolation (180/180 updates, lock acquired every time) and failed only under full-suite load. The read-modify-write is now skipped and reported as failure when the lock cannot be taken; the durable record is the append-only `flow-trace.jsonl` stream, which a single `O_APPEND` write cannot interleave. `record_policy_execution` accordingly reports success on that append rather than on the best-effort aggregate. A full-file replace under `atomic_write_text` keeps the opposite behavior deliberately -- an unlocked replace can lose an update but can never corrupt the file.
- **Version drift the broken sync had been hiding** -- `langgraph_engine/__init__.py` still declared `__version__ = "1.19.1"` and `SRS.md` said `1.20.0`. Both now match `VERSION`; a test asserts every hand-written reference agrees.

### Removed

- **`scripts/tools/bump-version.sh`** -- dead foreign code. It invoked `bump-version.py` and `update-docs.py` (neither exists in this repo) and staged `src/app.py` and `templates/base.html` (leftovers from an unrelated Flask project), on top of carrying the same off-by-one `PROJECT_ROOT`. `release.py` is the working release path.

---

## [1.21.0] - 2026-07-30

### Fixed

- **Hooks were not session-aware and fought each other over shared files** -- Claude Code passes a `session_id` in every hook stdin payload and no hook read it. Seven independent resolvers (`project_session.py`, `policy_tracking_helper.py`, `pre_tool_enforcer/loaders.py`, `post_tool_tracker/loaders.py`, `stop_notifier/voice.py`, `src/mcp/base/persistence.py`, `scripts/helpers/session_resolver.py`) each guessed the session from `.current-session.json`, a pointer file only the `session_create` MCP tool ever wrote -- so it had been frozen since 2026-03-17 while hooks kept appending to that 4-month-old session folder. Two of those resolvers were dead code: `scripts/helpers/session_resolver.py` read a `session_id` key the pointer file never had, and every resolver rejected IDs lacking a `SESSION-` prefix, which is exactly the shape of Claude's own payload UUID.
- **New `hooks/session_context.py` owns session identity** -- resolution order is bound payload `session_id` -> `CLAUDE_SESSION_ID` env -> pointer file -> legacy progress file. Each hook calls `bind_session(payload)` immediately after parsing stdin, which publishes the identity process-wide (and to child processes) so no call signature had to change. All seven resolvers now delegate to it.
- **Two incompatible session ID generators produced two folders per run** -- `context_sync/session_loader.py` minted `session-<ts>-<hex8>` and overwrote the `SESSION-<ts>-<suffix>` ID that `3-level-flow.py` had already set. Hooks validate the `SESSION-` prefix, so the engine's ID was rejected by all of them. The node now inherits the caller's ID and normalizes it; generation is a last-resort fallback only.
- **Two session roots (split brain)** -- hooks hardcoded `{memory}/logs/sessions` while `context_sync/helpers.py` fell back to `~/.claude/logs/sessions` on a failed `src/` import, leaving 569 session directories in a tree nothing read. Both sides now resolve the root through `session_context.get_sessions_root()`.
- **`flow-trace.json` corruption from concurrent read-modify-write** -- `record_policy_execution()` read, mutated and rewrote the file with no lock, from pre-tool, post-tool and stop hooks firing concurrently; one session folder held 44 `flow-trace.corrupt-*` archives (three within the same minute). Writes now run under a cross-process `FileLock` with atomic `os.replace`, plus an append-only `flow-trace.jsonl` companion stream written with a single `O_APPEND` `os.write`.
- **`session-progress.json` was one global file shared by every session and project** -- observed carrying `modified_files_since_commit` entries from `claude-global-library` while the active session was `claude-workflow-engine`. Progress is now per-session at `sessions/{SESSION_ID}/progress.json`, stamped with its `session_id`; the global file remains read-only as a fallback for pre-existing sessions. `save_session_progress()` also no longer truncates the target with mode `"w"` before taking its lock.
- **Unresolved sessions fabricated a `sessions/unknown/` folder** -- `policy_tracking_helper.get_session_id()` defaulted to the literal string `"unknown"`, so every failed resolution appended into one directory that looked like a real session. Those records now route to `sessions/_unresolved/`.
- **Warm PreToolUse daemon leaked session state across requests** -- the long-lived daemon reused `loaders._flow_trace_cache` from whichever session first populated it. Each request now binds its own session and resets session-scoped caches.

- **CI went red on every branch when `mcp` 2.0.0 was released** -- unrelated to the session work, surfaced by it. `requirements.txt` carried an unbounded `mcp>=1.0.0`; mcp 2.0.0 renamed `FastMCP` to `MCPServer` and moved `mcp.server.fastmcp.*` to `mcp.server.mcpserver.*`, so `src/mcp/session_mcp_server.py`'s `from mcp.server.fastmcp import FastMCP` fails with `ModuleNotFoundError` and collection aborts. Confirmed as dependency drift rather than a code regression by re-running main's last green run (commit `66bd654`, green 2026-07-26) with a fresh install: it now fails identically. Bounded to `mcp>=1.0.0,<2.0.0`; the 2.x migration spans this repo plus the 13 `mcp-*` server repos and is tracked separately.

- **`mcp` 2.x support; the `<2.0.0` bound from earlier in this release is removed** -- mcp 2.0.0 renamed `FastMCP` to `MCPServer` and moved `mcp.server.fastmcp.*` to `mcp.server.mcpserver.*`, with the v1 path gone and no alias. All 22 server files across this repo and the `mcp-*` fleet now use a two-line version probe that prefers the v2 name and falls back to v1, so each repo runs under either major version and can be upgraded independently -- a hard cut would have broken every repo not migrated in the same breath, since they all share one installed `mcp` package. Nothing else needed changing: `MCPServer(name, instructions=...)`, `@mcp.tool()` and `mcp.run(transport="stdio")` are identical in both versions. Verified by loading all 22 servers (292 tools registered, counts unchanged) and resolving the probe under both mcp 1.26.0 and 2.0.0.

### Added

- **`scripts/tools/migrate_session_dirs.py`** -- consolidates historical session directories onto one root and one ID format. Move-only, never deletes; anything not cleanly normalizable goes to a timestamped `sessions/_archive/` folder. Dry run by default, `--apply` to execute. Applied: 1264 directories case-normalized, 148 renamed, 2032 files merged, orphan root drained, `unknown/` archived, 0 failures, 0 empty directories left behind.
- **`tests/test_session_context.py`** -- 34 tests covering normalization of all three ID forms, resolution precedence, per-session scoping, path-traversal rejection, IDE-mode roots, and concurrency regression tests that assert 180 threaded updates leave the aggregate parseable with no lost records and 200 concurrent JSONL appends produce exactly 200 valid lines.

---

## [1.20.3] - 2026-07-25

### Changed

- **`agent_persona.py` PreToolUse gate message clarified** -- the `[GENERIC-OK]` escape hatch already accepted any generic subagent spawn, but its message only described "genuinely generic one-off tasks". Documented that it also covers recurring content-authoring tasks where no persona exists to inject because the persona/skill itself is what the task produces (e.g. authoring a new `SKILL.md`/`agent.md` for a library domain that doesn't have that persona yet). No logic change.

---

## [1.20.2] - 2026-07-22

### Fixed

- **CI red on `main` for 5 consecutive runs** -- 9 tests (`test_faithfulness_gate.py`, `test_import_manager.py`, `test_kg_routing.py`, `test_library_resolver.py`) required the real `claude-global-library` sibling checkout, which exists on developer machines but is never checked out on the GitHub Actions runner. Moved all 9 to `tests/integration/test_library_resolver_real_sibling.py` with a `pytest.mark.skipif` guard keyed on sibling-directory presence, so they run fully in local dev and skip cleanly in CI instead of hard-failing.

---

## [1.20.1] - 2026-07-22

### Fixed

- **Non-ASCII characters in `library_adapter.py` docstrings** -- three section-symbol characters replaced with "Section" to satisfy the Windows/cp1252 ASCII-only file check.

---

## [1.20.0] - 2026-07-12

Major release: flat -> domain-subpackage migration, Step 0 TODO-decomposition pipeline,
audited-deficiency remediation, and a standards / logging hardening pass.

### Added

- **Domain subpackages** -- flat `langgraph_engine/*.py` modules reorganized into focused packages: `analysis/`, `context/`, `engine_logging/`, `github/`, `metrics/`, `quality/`, `security/`, `skills/`, `standards/` (backward-compat shims kept at the old paths).
- **Step 0 TODO-decomposition pipeline** -- the monolithic orchestrator call is replaced by `prompt_gen_expert_caller -> todo_decomposer -> todo_executor` (per-TODO agent execution).
- **SRS / UML / architecture lifecycle rules** added under `rules/`.

### Changed

- **Graph factory unified** -- `verify_node` runtime-verification wrapping moved into `orchestrator.create_flow_graph`; duplicate `pipeline_builder.py` removed; `ENABLE_RUNTIME_VERIFICATION` now live.
- **error_logger console output routed through the shared logger** (severity-based dispatch; `_print_error` -> `_log_error`).
- **~180 silent `except Exception: pass`** across 44 modules narrowed to specific exception types + `logger.debug/warning` (Rule 2: no silently-swallowed exceptions).

### Fixed

- **loguru interpolation bug** -- 124 `logger.<level>("...%s...", arg)` calls across 17 loguru-backed files silently dropped their positional args (loguru uses `str.format`, not %-interpolation); converted to brace-style `"...{}...", arg`.
- **Step 0 planning chain revived** -- node<->caller CLI-flag mismatch, wrong return-key read, and a hardcoded 30s timeout overriding the STEP0_* budgets; all repaired.
- **level1_sync hyphen->underscore rename completed** -- session pruning and preference / pattern / context features (previously silent no-ops) restored.
- **Red CI greened** -- test suites repointed from deleted hyphen modules to real subpackage locations; `llm_call` neutralized in the unit suite (no real `claude` subprocess) and `github`/`quality` added to the PEP 562 `_LAZY_SUBMODULES` self-heal so `unittest.mock.patch` dotted targets resolve on Python 3.10.
- **Post-migration review fixes** -- the `step_logger` shim now re-exports `_summarize_result` (previously `ImportError` on every step-log write, escaping the `OSError`-only handler); fixed an `exc` name-clobber in the SonarQube auto-fixer backup-restore path (`NameError` on double-failure); the `metrics` aggregator counts `"COMPLETED"` status toward `success_rate` again. The legacy `complexity_distribution` histogram (tied to the removed 1-10 `complexity` field) is intentionally dropped in favor of the 1-25 `combined_complexity_score`.

### Docs

- CLAUDE.md: corrected directory layout (`langgraph_engine/` is at repo root, not under `scripts/`), rewrote the Step 0 flow (todo-decomposition), and refreshed Quick Info counts. README version + test badges updated (1.20.0, 45 test files).

---

## [1.19.3] - 2026-04-19

### Fixed

- **Level -1 regex: single-char escape sequences still matched** -- `%d:\n`, `%s:\t` were matched because `%` is not a word char so negative lookbehind passed. Fixed by requiring 2+ chars after `:\` (first char `[A-Za-z0-9_]` + at least one more). Prevents `test_call_graph_analyzer.py` fixture corruption. (Issue #229, PR #230)
- **`OPTIONS:\n` and `KB SUGGESTIONS:\n` restored** -- These strings in `recovery.py` were corrupted to `/n` by the old auto-fix bug. Restored in PR #230. (Issue #225)
- **Full escape sequence corruption audit** -- 6 additional `/n` corruptions fixed across `github_code_review.py`, `steps8to12_github.py`, `steps8to12_jira.py`, `prompt-generator.py`, `test_call_graph_analyzer.py`. (Issue #226, PR #232)
- **ASCII encoding: 37 non-ASCII Python files fixed** -- Replaced em dashes, arrows, box-drawing chars, emoji, curly quotes with ASCII equivalents. Level -1 ASCII check now passes. (Issue #227, PR #231)

### Files Changed

| File | Change |
|------|--------|
| `langgraph_engine/level_minus1/nodes.py` | Detection regex: 2-char minimum path segment |
| `langgraph_engine/level_minus1/recovery.py` | Fix regex: 2-char min + restored `OPTIONS:\n` |
| `langgraph_engine/level3_execution/github_code_review.py` | Restored `\n` escape sequences |
| `langgraph_engine/level3_execution/steps8to12_github.py` | Restored `\n` escape sequences |
| `langgraph_engine/level3_execution/steps8to12_jira.py` | Restored `\n` escape sequences |
| `tests/test_call_graph_analyzer.py` | Restored `\n` in fixture source string |
| 37 Python files | Replaced non-ASCII chars with ASCII equivalents |

---

## [1.19.2] - 2026-04-19

### Fixed

- **Level -1 Windows path regex corrupts escape sequences** — `nodes.py` detection and `recovery.py` fix regex both used `([A-Za-z]):\\([\w\\. \-]+)` which matched any `<letter>:\<word>` sequence. This caused false positives on Python escape sequences: `"Either:\n"` became `"Either:/n"`, `r"\s+"` patterns became `r"/s+"`. Fixed by adding `(?<![A-Za-z0-9_])` negative lookbehind so only real Windows drive paths (`C:\Users\...`) are matched. (Issue #222, PR #223)
- **stop-notifier shim simplified** — replaced `importlib.util` spec-loading with `sys.path` insert + direct import, consistent with other hook shims. (Issue #220, PR #221)

### Files Changed

| File | Change |
|------|--------|
| `langgraph_engine/level_minus1/nodes.py` | Detection regex: added negative lookbehind, switched from `"\\" in content` to compiled regex |
| `langgraph_engine/level_minus1/recovery.py` | Fix regex: added `(?<![A-Za-z0-9_])` negative lookbehind |
| `hooks/stop-notifier.py` | Simplified from 27-line `importlib.util` loader to 15-line `sys.path` shim |

---

## [1.19.1] - 2026-04-15

### Fixed — CI Failures

- **Python 3.9 dependency conflict** — `mcp>=1.0.0` requires Python>=3.10; CI matrix updated from `["3.9","3.11"]` to `["3.10","3.11"]`; `pyproject.toml` `requires-python` updated from `>=3.9` to `>=3.10`; Python 3.9 classifier removed
- **Python 3.11 collection error** — `tests/test_session.py` was a misplaced Flask scratch script from the `claude-insight` project (not a pytest file, imported `flask` which is not installed); deleted
- **4 untracked test files** — `tests/e2e/conftest.py`, `tests/e2e/test_full_mode_runtime_verification.py`, `tests/e2e/test_hook_mode_runtime_verification.py`, `tests/integration/test_runtime_verification_integration.py` were documented in CHANGELOG v1.18.0 as added but never committed; now committed

### Changed

- **README roadmap** — removed redundant "Past Releases" summary table (full history already in CHANGELOG); renamed "Next" to "Upcoming"; updated Python badge and prerequisites from 3.9+ to 3.10+

### Files Changed

| File | Change |
|------|--------|
| `.github/workflows/ci.yml` | Python matrix: `["3.9","3.11"]` → `["3.10","3.11"]` |
| `pyproject.toml` | `requires-python = ">=3.9"` → `">=3.10"`; removed 3.9 classifier |
| `tests/test_session.py` | Deleted (misplaced Flask script, not a pytest file) |
| `tests/e2e/conftest.py` | Added (was untracked since v1.18.0) |
| `tests/e2e/test_full_mode_runtime_verification.py` | Added (was untracked since v1.18.0) |
| `tests/e2e/test_hook_mode_runtime_verification.py` | Added (was untracked since v1.18.0) |
| `tests/integration/test_runtime_verification_integration.py` | Added (was untracked since v1.18.0) |
| `README.md` | Python badge + prerequisites updated to 3.10+; roadmap cleanup |

---

## [1.19.0] - 2026-04-15

### Added — CI & Distribution

- **GitHub Actions CI** (`.github/workflows/ci.yml`) — auto-triggers on push/PR to `main`; paths-ignore for docs/uml/drawio/md; Python 3.9 + 3.11 matrix; `concurrency: cancel-in-progress`
- **Hard CI gates** — `secrets_check.py` exit-1 gate runs first; unit tests and integration tests are mandatory (no `continue-on-error`)
- **32 offline integration tests** (`tests/integration/`) — uses `responses` mock library; covers full GitHub PR lifecycle (issue → branch → PR → merge → close); runs in ~0.3s, no GitHub token required
- **PyPI packaging** — `pyproject.toml` (hatchling, PEP 621), `MANIFEST.in` (includes policies/, rules/, templates/), `requirements-dev.txt` (responses, pytest-cov, ruff)
- **PyPI publish workflow** (`.github/workflows/publish.yml`) — fires automatically on GitHub Release; `pip install claude-workflow-engine`
- **`langgraph_engine/__init__.py`** — `__version__ = "1.19.0"` added; importable package version
- **`sync-version.py` extended** — now keeps `__version__` in `langgraph_engine/__init__.py` in sync on version bumps

### Files Added

| File | Purpose |
|------|---------|
| `.github/workflows/ci.yml` | Auto-CI on push/PR to main |
| `.github/workflows/publish.yml` | PyPI publish on GitHub Release |
| `pyproject.toml` | Package metadata (hatchling, PEP 621) |
| `MANIFEST.in` | sdist asset inclusion (policies/, rules/, templates/) |
| `requirements-dev.txt` | Dev deps: responses, pytest-cov, ruff |
| `tests/integration/conftest.py` | Mock GitHub API fixtures (responses library) |
| `tests/integration/test_github_integration.py` | 27 offline endpoint tests |
| `tests/integration/test_github_pr_workflow.py` | 5 lifecycle tests (issue→PR→close) |
| `langgraph_engine/__init__.py` | `__version__ = "1.19.0"` |
| `scripts/tools/sync-version.py` | Extended to sync `__version__` on bumps |

---

## [1.18.0] - 2026-04-14

### Added — Runtime Verification
- Runtime Verification package (`langgraph_engine/runtime_verification/`)
- `NodeContract` DSL: `PreconditionSpec`, `PostconditionSpec`, `InvariantSpec`, `Violation`, `NodeContract` dataclasses
- `RuntimeVerifier` + `NullVerifier` -- Registry + Null Object + Singleton patterns; <5ms per-node overhead
- `@verify_node(contract)` decorator -- non-invasive wrapping, zero overhead when `ENABLE_RUNTIME_VERIFICATION=0`
- Level transition guards for 4 pipeline boundaries (`level_minus1->level1`, `level1->level3`, `pre_analysis->step0`, `step0->step8`)
- `schema_verifier`: `verify_orchestration_prompt()`, `verify_orchestrator_result()` for LLM output validation
- `VerificationReport` dataclass with `to_dict()` for JSON-serialisable FlowState storage
- `QualityGate` Gate 5: `verification_gate` -- non-strict by default, halts on `STRICT_RUNTIME_VERIFICATION=1`
- `FlowState` keys: `verification_report: Optional[Dict]`, `verification_violations: List[str]`
- Env vars: `ENABLE_RUNTIME_VERIFICATION=0`, `STRICT_RUNTIME_VERIFICATION=0`, `VERIFICATION_LOG_LEVEL=WARNING`
- **34 unit tests** — `test_runtime_verifier` (15), `test_level_transition_guards` (8), `test_schema_verifier` (7), `test_quality_gate_verification` (4)
- **E2E tests** — `tests/e2e/test_hook_mode_runtime_verification.py` (11 tests, Hook Mode), `tests/e2e/test_full_mode_runtime_verification.py` (9 tests, Full Mode)
- **7 integration tests** — `tests/integration/test_runtime_verification_integration.py`

### Added — Observability Exposure
- **`/health` endpoint** — `verification` snapshot block added: `enabled`, `total_violations`, `critical_violations`, `last_run_ms`
- **Prometheus counter** — `verification_violations_total` (9th metric); labels: `level`, `node`; incremented on every violation
- **OpenTelemetry spans** — `runtime_verification.verify_node` span wraps every `@verify_node` call; 4 attributes: `node.name`, `contract.name`, `violations.count`, `violations.critical`

### Architecture
- ADR-003: Decorator pattern over node subclassing
- ADR-004: Opt-in default (`ENABLE_RUNTIME_VERIFICATION=0`)
- ADR-005: No LLM/network/I/O calls in verifier (enforces <5ms latency contract)

---

## [1.17.0] - 2026-04-10

### Added — Open Source Readiness

- **Community files** — `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `SUPPORT.md`, issue templates, PR template
- **GitHub Discussions enabled** — feature requests, integration questions, workflow sharing, Q&A
- **All 13 MCP server repos made public** under [techdeveloper-org](https://github.com/orgs/techdeveloper-org/repositories)
- **README rewrite** — full open-source-grade documentation (architecture, benchmarks, MCP table, community section)

### Fixed — F821 Undefined-Name Audit (issues #212–#216)

- `hooks/stop_notifier/` — 30 F821 errors fixed; missing imports restored (#212)
- `langgraph_engine/level3_execution/nodes/` — 17 F821 errors fixed (#213)
- `langgraph_engine/diagrams/drawio/converter.py` — ~80 F821 errors fixed; `S_*` constants + logger imported (#214)
- `scripts/github_pr_workflow/` — 12 F821 errors fixed; missing `git_ops` imports restored (#215)
- 4 files — stale `# ruff: noqa: F821` suppressors removed after fixes (#216)

### Changed

- `ruff check .` — passes clean with zero suppressors across all fixed files

---

## [1.16.1] - 2026-04-07

### Changed — Diagram Output Restructure + Configurable Paths

- **`uml/` moved to project root** — previously `docs/uml/`, now at `<target_project>/uml/` (top-level, not nested under docs)
- **`drawio/` moved to project root** — previously `docs/drawio/`, now at `<target_project>/drawio/` (top-level)
- **`UML_OUTPUT_DIR` env var** — overrides the UML output directory; relative paths resolved against target project root, absolute paths used as-is; defaults to `uml/`
- **`DRAWIO_OUTPUT_DIR` env var** — overrides the draw.io output directory; same resolution logic; defaults to `drawio/`
- **`.env.example`** — added `DIAGRAM OUTPUT DIRECTORIES` section documenting both new env vars
- **`rules/11-documentation-files.md`** — exemption list updated: `uml/` and `drawio/` at root are now auto-generated exempt dirs

### Files Updated

| File | Change |
|------|--------|
| `langgraph_engine/diagrams/legacy_generator.py` | `__init__` reads `UML_OUTPUT_DIR`; absolute/relative path logic |
| `langgraph_engine/level3_execution/documentation_manager.py` | `_generate_drawio_diagrams()` reads `DRAWIO_OUTPUT_DIR`; relative path in return values |
| `scripts/architecture/generate_system_diagram.py` | `__main__` block reads `DRAWIO_OUTPUT_DIR` |
| `scripts/tools/create_mcp_repos.py` | Fixed stale `DRAWIO_OUTPUT_DIR` default (`docs/diagrams/` → `drawio/`) |
| `tests/test_uml_generators.py` | Updated test assertions to expect `uml/` not `docs/uml/` |
| `CLAUDE.md`, `README.md`, `rules/11-documentation-files.md` | Directory layout references updated |

### Why

Diagram output directories belong at the target project root alongside source code, not buried inside `docs/`. This matches the convention for auto-generated artifacts. Env var configurability allows different projects to direct output wherever needed (e.g. `diagrams/uml`, `/tmp/preview`, a custom CI artifacts path).

---

## [1.8.0] - 2026-03-28

### Added — Orchestration Template Fast-Path

- **`--orchestration-template=PATH` CLI flag** in `3-level-flow.py` — accepts a pre-filled JSON template that bypasses Steps 0-5 entirely and routes directly to Step 6 (skill validation)
- **`_load_orchestration_template(path)`** — validates required fields (`task_type`, `complexity`, `skill`/`skills`, `agent`/`agents`) and returns parsed dict; raises `ValueError` on malformed input
- **Template fast-path node logic** in `orchestration_pre_analysis_node` — when template is detected, injects all step 0-5 FlowState fields and returns early (before call graph scan)
- **`template_fast_path` routing** in `route_pre_analysis` — two-way priority routing: Template (→ `level3_step6`) > miss (→ `level3_step0_0`)
- **`orchestration_template` and `template_fast_path` FlowState fields** in `state_definition.py`
- **`level3_step6` conditional edge** added to `orchestrator.py` pre-analysis routing map
- **`orchestration_template.example.json`** — fully annotated example template with all supported fields
- **README: Orchestration Template Fast-Path section** — full explanation with before/after comparison, decision tree, field reference, and fail-safe behavior
- **README: Pre-Analysis Decision Tree updated** — now shows two-priority routing with Template as highest priority

### Performance Impact

| Metric | Before (full pipeline) | After (template fast-path) |
|--------|----------------------|---------------------------|
| LLM calls (hook mode) | 7-8 calls | **1 call** (Step 10 only) |
| Hook mode latency | ~60 seconds | **~15 seconds** |
| LLM cost reduction | baseline | **~87% reduction** |
| Pipeline determinism | LLM-dependent | **Fully deterministic** (Steps 0-5) |

### Changed

- `route_pre_analysis` — extended from 1-way to 2-way routing (template > normal)
- `orchestrator.py` conditional edges map — added `"level3_step6"` target
- `README.md` — "How the Engine Reduces LLM Calls" table updated with Template Fast-Path as new top entry
- `README.md` — Running the Pipeline section updated with `--orchestration-template` usage

### Fail-Safe Design

Template fast-path is fail-open: any error (file not found, invalid JSON, missing fields, runtime exception) logs a warning and falls through to the normal pipeline. No pipeline interruption.

---

## [1.5.0] - 2026-03-21

### Added — Modular Architecture (9 New Packages)

- `core/` — Cross-cutting abstractions: LazyLoader, get_logger, node_error_handler, safe_execute, NodeResult, create_integration_hook, get_infra, create_step_node, StepExecutionContext
- `state/` — FlowState split into 6 modules: state_definition, step_keys, reducers, toon_format, context_optimizer, __init__
- `routing/` — All 7 routing functions extracted from orchestrator.py, split by pipeline level
- `helper_nodes/` — 11 helper node functions split by concern (context, output, step, standards, level_minus1)
- `diagrams/` — Strategy Pattern: DiagramFactory + 13 AbstractDiagramGenerator subclasses (class, sequence, activity, state, component, package, usecase, object, deployment, communication, composite, interaction + AST analyzer + Kroki renderer)
- `parsers/` — Abstract Factory: ParserRegistry + 4 language parsers (PythonASTParser, JavaRegexParser, TypeScriptRegexParser, KotlinRegexParser)
- `sonarqube/` — Facade: SonarQubeScanner + api_client, lightweight_scanner, result_aggregator, auto_fixer, config
- `integrations/` — Abstract Factory + Template Method: IntegrationRegistry + AbstractIntegration (Create/Update/Close lifecycle) + GitHub, Jira, Figma, Jenkins concrete adapters
- `pipeline_builder.py` — Builder Pattern: PipelineBuilder with chainable add_level_minus1(), add_level1(), add_level2(), add_level3(), build() + create_flow_graph() convenience function

### Changed

- `flow_state.py` — Reduced to 27-line backward-compat shim (re-exports from `state/`)
- `uml_generators.py` — Backward-compat note added; DiagramFactory is new entry point
- `call_graph_builder.py` — Backward-compat note added; ParserRegistry is new entry point
- VERSION bumped: 1.4.1 → 1.5.0
- Total Python files: 295+ → 360+ (65 new files in 9 packages)
- LangGraph Engine modules: 92 → 155+
- SRS (`scripts/System_Requirement_Analysis.md`) — Complete rewrite with proper project content

### Design Patterns Applied

- Factory Method — create_integration_hook, create_step_node, PipelineBuilder.add_level*
- Abstract Factory — ParserRegistry (4 languages), IntegrationRegistry (4 services)
- Strategy — DiagramFactory (13 diagram types, swappable at runtime)
- Decorator — node_error_handler, safe_execute
- Builder — NodeResult fluent builder, PipelineBuilder chain
- Facade — SonarQubeScanner (api + lightweight + aggregator unified)
- Template Method — AbstractIntegration lifecycle (create/on_branch/update/on_review/close)
- Registry (DSA) — DiagramFactory, ParserRegistry, IntegrationRegistry hash maps

### Tests

- 1,608 tests passing (133 core modularization tests verified)

---

## [1.4.1] - 2026-03-18

### Added

- Step 10 transitions and updates for Jira + Figma workflows
- Figma MCP server + design-to-code pipeline integration
- CLI interface, setup wizard, and getting started guide

### Changed

- Full integration lifecycle (Create → Update → Close) for Jira and Figma

---

## [1.4.0] - 2026-03-15

### Added

- Jira integration (dual GitHub+Jira issue tracking, Steps 8/9/11/12)
- Jenkins CI/CD integration (Steps 10/11)
- SonarQube scanner with auto-fix loop
- Quality gate enforcement (4 gates)
- Unit test auto-generation (4 languages)
- Integration test generation (CallGraph call-path based)
- Coverage analyzer (AST-based, risk-prioritized)

---

## [1.3.0] - 2026-03-10

### Added

- Call graph v2.0 (class-level FQN, 578 classes, 3,985 methods, 4 languages)
- UML generators (13 diagram types, CallGraph-powered)
- Metrics aggregator + dashboard

---

## [1.0.0] - 2026-03-01

### Added

- 4-Level pipeline architecture (Level -1, 1, 2, 3)
- 15-step SDLC automation
- 19 MCP servers (323 tools)
- GitHub integration (issue, branch, PR, merge, review)
- Policy system (63 policies)
- Hook system (UserPromptSubmit, PreToolUse, PostToolUse, Stop)
- Hybrid LLM inference (4 providers)
- Session management + TOON compression

---

[1.19.0]: https://github.com/techdeveloper-org/claude-workflow-engine/compare/v1.18.0...v1.19.0
[1.18.0]: https://github.com/techdeveloper-org/claude-workflow-engine/compare/v1.17.0...v1.18.0
[1.17.0]: https://github.com/techdeveloper-org/claude-workflow-engine/compare/v1.16.1...v1.17.0
[1.16.1]: https://github.com/techdeveloper-org/claude-workflow-engine/compare/v1.8.0...v1.16.1
[1.8.0]: https://github.com/techdeveloper-org/claude-workflow-engine/compare/v1.5.0...v1.8.0
[1.5.0]: https://github.com/techdeveloper-org/claude-workflow-engine/compare/v1.4.1...v1.5.0
[1.4.1]: https://github.com/techdeveloper-org/claude-workflow-engine/compare/v1.4.0...v1.4.1
[1.4.0]: https://github.com/techdeveloper-org/claude-workflow-engine/compare/v1.3.0...v1.4.0
[1.3.0]: https://github.com/techdeveloper-org/claude-workflow-engine/compare/v1.0.0...v1.3.0
[1.0.0]: https://github.com/techdeveloper-org/claude-workflow-engine/releases/tag/v1.0.0
