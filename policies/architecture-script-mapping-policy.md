# Architecture Script Mapping Policy

**Status:** Reference only (not enforced)
**Version:** 3.0.0
**Last Updated:** 2026-12-26

## Overview

No intent-to-script mapping exists. The engine does not read a task and pick or
run a migration, code generation or other automation script for it, whether for
Flyway, Liquibase, OpenAPI or any other tool. This file is an inventory only. It
adds no gate and no warning.

## What the pipeline runs

| Script | Run by | What it does |
|---|---|---|
| `sdlc_engine/nodes/architecture/prompt_gen_expert_caller.py` | Step 1, through `call_execution_script("prompt_gen_expert_caller")` in `sdlc_engine/nodes/task_orchestration.py` | Assembles the orchestration prompt. It makes no LLM call. |
| `sdlc_engine/context/architecture/pattern_detector.py` | Level 1, loaded in process by `sdlc_engine/context/context_loader.py` | Records technology names from the current project (`cross-project-patterns-policy.md`). |
| `sdlc_engine/context/architecture/session_pruner.py` | Level 1, loaded in process by `sdlc_engine/context/session_loader.py` | Archives old files named `session-*` or `session_*`. Session folders are not archived (`session-management-policy.md`). |
| `sdlc_engine/context/architecture/preference_tracker.py` | Level 1, loaded in process by `sdlc_engine/context/session_loader.py` | Counts names mentioned in past sessions (`user-preferences-policy.md`). |

None of them is picked from the task text. The template fast path skips Step 1,
and then the prompt script is not run; Level 1 is not affected.

## sdlc_engine/context/architecture/

Three of the files in this folder are run by Level 1, as listed above. The fourth
is run by hand:

| File | Kind | Use |
|---|---|---|
| `sdlc_engine/context/architecture/context_monitor.py` | Manual command | Reports the size of the text files in a session folder (`context-management-policy.md`). No pipeline node calls it. |

## scripts/architecture/

| File | Kind | Use |
|---|---|---|
| `scripts/architecture/generate_system_diagram.py` | Manual command | Writes `drawio/system-architecture.drawio` when a person runs it. Nothing calls it. The diagram it draws describes an older pipeline. |
| `scripts/architecture/03-execution-system/failure-prevention/failure-kb.json` | Data | Known failure patterns. |

### failure-kb.json

No part of the running pipeline reads this file. Its only loader is
`hooks/pre_tool_enforcer/loaders.py`, which belongs to a hook that is not
registered (ADR-006), so only that hook code and the tests that load it can
reach it. The file is kept.

## Unused files

These are kept, but the pipeline never runs or reads them.

| File | Note |
|---|---|
| `sdlc_engine/nodes/architecture/00-prompt-generation/anti_hallucination_enforcement.py` | No caller. |
| `sdlc_engine/nodes/architecture/00-prompt-generation/prompt_generator.py` | No caller. |
| `sdlc_engine/llm/prompt_generator.py` | No caller. It duplicates the file above. |
| `sdlc_engine/nodes/architecture/01-task-breakdown/task_auto_analyzer.py` | No caller. Tests read it. |
| `sdlc_engine/nodes/architecture/failure-prevention/failure-kb.json` | No reader. |
| `policies/03-execution-system/failure-prevention/failure-kb.json` | No reader. |

## History

Versions 1.0.0 and 2.0.0 listed mapped scripts and a migration table. Those
lists named files and a package that are no longer in the repository; they are
kept only in git history.
