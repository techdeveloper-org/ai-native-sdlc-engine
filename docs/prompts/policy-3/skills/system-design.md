# system-design

**Library source:** `claude-global-library/skills/system-design/SKILL.md` (981 lines)
**Status:** active

---

## 1. Mandate for this task

Treat the Level 0 guard as a staged pipeline whose node order is a design decision with a stated ordering dependency and a bounded retry loop.

## 2. Concrete actions

- Rewrite edges at `pipeline/orchestrator.py:597-600` to `START -> windows -> encoding -> unicode -> merge`, keeping node names at `:591-594` unchanged.
- Retarget the back-edge at `:627` from `preflight_guard_unicode` to `preflight_guard_windows`.
- State the ordering rationale: path normalisation precedes byte-sensitive scans; console reconfiguration is a process-level side effect with no ordering dependency.
- Record the failure-mode table: windows fail -> encoding still runs; null-byte fail -> non-retryable; unicode fail -> pipeline continues.

## 3. Constraints

Registry IDs: S001, S002, S003, S004, S005, S006, S007

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

`grep -n "preflight_guard_windows\|fix_preflight_guard" sdlc_engine/pipeline/orchestrator.py` shows the new order and the retry target.

## 5. Bearing on deferred work

L1 (loop correctness) inherits the failure-mode table.
