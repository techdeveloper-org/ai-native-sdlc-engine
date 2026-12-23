# 00 — MASTER ORCHESTRATION

**Read this file first. Then `01-SHARED-CONTEXT.md`. Then your own agent file.**

Issue **#352** · Branch `feature/352-policy-3-unicode-v210` · VERSION `2.1.1 → 2.2.0`

---

## What this bundle is

A complete, executable multi-agent instruction set for one change: elevating
`policies/unicode-fix-policy.md` to v2.1.0 and fixing the three defects that make the current
implementation dishonest about it.

- **17 agent files** — one per agent, each independently executable
- **62 skill files** — one per applicable skill, each a mandate for *this* task
- **2 spine files** — shared context and the 655-entry constraint registry

Every file is self-contained enough to hand to its agent alone, and every file links to the
spine rather than restating it.

---

## Execution model

```
P0a ──■ STOP ── P1 ──┬── P2 ── P3 ──┐
                    │               ├── P5 ── P6
                    └── P4 ─────────┘
```

The **STOP** after P0a is deliberate: the bundle is committed and reviewed before any engine
code changes.

| Phase | Work | Owner | Gate |
|---|---|---|---|
| **P0a** | Commit the bundle | prompt-generation-expert | 83 files, all sections present |
| **─** | **STOP — user checkpoint** | — | — |
| **P1** | ADR | solution-architect | 6 decisions recorded |
| **P2** | `scan_utils` → `console_bootstrap` → 7 delegations | python-backend-engineer | `compileall`; F2 clean |
| **P3** | `unicode_scan` → node rewrite → containment → reorder | python-backend-engineer | `compileall`; F5 |
| **P4** | Policy text + doc sync | solution-architect | F1: every line has evidence |
| **P5** | Tests + full regression | unit-testing-specialist, qa-testing-agent | 152/152 + new green |
| **P6** | Commit → PR → merge → close | orchestrator-agent | PR references #352 |

**Parallelism:** P2 and P4 are independent after P1. P3 hard-depends on P2. P5 needs P3 and P4.

**Within P2, order matters:** `scan_utils.py` → `console_bootstrap.py` → the 7 delegations.
The reverse leaves call sites importing a module that does not exist yet.

**Within P3, order matters:** `unicode_scan.py` → node rewrite → containment → reorder.
Containment precedes the reorder so the reorder's gates run against a safe fixer.

---

## Agent roster

| # | Agent | Model | Phase | Skills | Depends on |
|---|---|---|---:|---:|---|
| 01 | `solution-architect` | opus | P1, P4 | 10 | — |
| 02 | `python-backend-engineer` | sonnet | P2, P3 | 11 | P1 |
| 03 | `refactoring-strategist` | sonnet | P2 | 2 | P1 |
| 04 | `graph-workflow-design-theory-engineer` | sonnet | P3 | 4 | P2 |
| 05 | `graph-orchestration-runtime-engineer` | sonnet | P3 | 4 | P2 |
| 06 | `multi-agent-graph-orchestration-engineer` | sonnet | P3 | 4 | P2 |
| 07 | `security-lead-auditor` | opus | P2, P3 | 5 | P1, P2 |
| 08 | `loop-engineering-architect` | sonnet | advisory | 3 | — |
| 09 | `harness-engineering-architect` | sonnet | advisory | 7 | — |
| 10 | `unit-testing-specialist` | sonnet | P5 | 4 | P3 |
| 11 | `qa-testing-agent` | sonnet | P5 | 8 | P3, P4 |
| 12 | `context-engineering-agent` | sonnet | P0–P6 | 3 | — |
| 13 | `context-faithfulness-engineer` | sonnet | P4, P5 | 3 | P1 |
| 14 | `prompt-generation-expert` | sonnet | P0 | 2 | — |
| 15 | `hallucination-detector` | sonnet | P5, P6 | 2 | P3 |
| 16 | `reliability-auditor` | sonnet | P5, P6 | 3 | P5 |
| 17 | `orchestrator-agent` | fable | all | 5 | — |

17 agents, 71 distinct skills (62 applicable + 9 excluded with reasons), 655 constraints.

---

## Parallel groups

```
Group 1 (no dependency, may run together)
  01 solution-architect        ── produces the ADR
  12 context-engineering       ── envelopes, continuous
  14 prompt-generation         ── bundle maintenance
  17 orchestrator-agent        ── coordination

Group 2 (after the ADR)
  02 python-backend-engineer   ── P2 implementation
  03 refactoring-strategist    ── P2 review
  07 security-lead-auditor     ── continuous audit
  08/09 loop + harness         ── advisory sections

Group 3 (after P2)
  04 graph-theory              ── structural sign-off
  05 graph-runtime             ── runtime sign-off
  06 graph-orchestration       ── parallelism sign-off
  02 python-backend-engineer   ── P3 implementation

Group 4 (after P3 + P4)
  10 unit-testing-specialist   ── fast tests
  11 qa-testing-agent          ── independent QA
  13 context-faithfulness      ── F1-F5 gates

Group 5 (before commit)
  15 hallucination-detector    ── claim verification
  16 reliability-auditor       ── final sign-off
```

---

## Gates

A phase advances only when its gate passes. A gate is a command, not an opinion.

### F2 — single console bootstrap

```bash
grep -rn 'reconfigure(encoding\|io.TextIOWrapper' sdlc_engine/ scripts/ | grep -v console_bootstrap
# expect: no output
```

### F3 — one retry bound

```bash
grep -rn "MAX_PREFLIGHT_ATTEMPTS *=" sdlc_engine/
# expect: exactly one assignment
```

### F4 — state keys in both files

```bash
for k in unicode_stdout_encoding unicode_stderr_encoding unicode_errors_policy \
         unicode_lossy_substitutions unicode_mixed_line_endings \
         unicode_control_char_files unicode_bidi_files; do
  grep -q "$k" sdlc_engine/routing/state_definition.py || echo "MISSING state_definition: $k"
  grep -q "$k" sdlc_engine/routing/step_keys.py         || echo "MISSING step_keys: $k"
done
# expect: no output
```

### F5 — graph order

```bash
grep -n "preflight_guard_windows\|fix_preflight_guard" sdlc_engine/pipeline/orchestrator.py
# expect: START -> windows; windows -> encoding; encoding -> unicode; unicode -> merge;
#         fix_preflight_guard -> preflight_guard_windows
```

### Baseline — Policy #2 must not regress

```bash
python -m pytest tests/test_encoding_scan.py tests/test_preflight_encoding_autofix.py \
  tests/test_encoding_validation_policy.py tests/test_windows_path_policy.py \
  tests/test_preflight_path_scan.py tests/test_preflight_recovery_hardening.py -q
# expect: 152 passed
```

### Secrets

```bash
python scripts/secrets_check.py   # expect exit 0
```

---

## Escalation — stop and ask a human

Stop the workflow and surface the question when any of these occur:

1. A change alters a call site outside `sdlc_engine/security/`.
2. Tests fail twice on the same step.
3. `preflight_recovery.py` does not compile after the containment change.
4. Any change alters the `preflight_status` value set (`"OK"` / `"FAILED"`).
5. One of the seven console sites needs behaviour the unified API cannot express.
6. An agent proposes working on a deferred issue (L1, L2, L3, P1, R1, R2, SEC1).

Do not silently widen scope. Do not background a dev agent the user is meant to watch.

---

## Arbitration

When two agents disagree:

| Dimension | Winner |
|---|---|
| Is it correct? | The agent whose evidence is a real `file:line` |
| What does a metric mean? | `code-quality-math-foundations-core` |
| What order do we work in? | `refactoring-prioritization-core` |
| Does it belong in this change? | `01-SHARED-CONTEXT.md` section 7 (deferral registry) |
| Anything unresolved | `orchestrator-agent` |

Tie-break beyond that: **correctness > sequencing > style**.

---

## Verification before declaring done

```bash
# 1. structure
python -m compileall -q sdlc_engine/security sdlc_engine/pipeline sdlc_engine/routing
python -c "import sdlc_engine.security as s; s.node_unicode_fix; s.MAX_PREFLIGHT_ATTEMPTS"
python -c "import sdlc_engine.pipeline.orchestrator"
python -c "from sdlc_engine.console_bootstrap import ensure_utf8_console"

# 2. the four grep gates above

# 3. the six new test files
python -m pytest tests/test_scan_utils.py tests/test_unicode_scan.py \
  tests/test_console_bootstrap.py tests/test_preflight_graph_order.py \
  tests/test_preflight_path_containment.py tests/test_unicode_policy_v21.py -q

# 4. the Policy #2 baseline (152/152)

# 5. the full sweep
python -m pytest tests/ -q

# 6. secrets
python scripts/secrets_check.py
```

---

## SDLC closure (P6)

| Step | Action |
|---|---|
| 1 | Commit the code with `refs #352` in the body |
| 2 | Bump `VERSION` `2.1.1 → 2.2.0` (new module + new policy minor) |
| 3 | `CHANGELOG.md`: move the `[Unreleased]` entries into a versioned entry |
| 4 | `SRS.md`: new FR under section 3.1 and a row in the section 6 Change Log (`rules/44`) |
| 5 | `README.md`: correct the policy table rows at 188 and 510 |
| 6 | `CLAUDE.md`: Architecture section per `rules/46` |
| 7 | UML + draw.io regeneration for class, package, component, sequence, activity, state, call-graph (`rules/45`) |
| 8 | Open the PR referencing #352 |
| 9 | Merge, then close #352 referencing the merge commit |

---

## What is NOT in this change

Named deferrals — see `01-SHARED-CONTEXT.md` section 7 for the full table with owners.

| Issue | Scope |
|---|---|
| **L1** | No-progress fingerprint, poison classes, per-class circuit breaker |
| **L2** | Terminal `preflight_halted` node; fatal flags have no reader |
| **L3** | Audit hash chain, sequence numbers, retention parameter |
| **P1** | Performance C3–C8 |
| **R1** | Split the 521-line `fix_preflight_guard_issues` |
| **R2** | Narrow the 19 broad `except Exception` sites |
| **SEC1** | Trojan-Source bidi narrowing inside STRING/COMMENT |

If an agent finds itself working on one of these, it has left the plan. Stop it.

---

## Quick start for an agent

1. Read `01-SHARED-CONTEXT.md` — ground truth, hallucination register, global rules.
2. Read your own `agents/<NN>-<slug>.md` in full.
3. Read the skill files it links to.
4. Do not read anything listed under your file's section 4.
5. Execute the directive; meet the acceptance checks; run the definition of done.
6. Report with evidence, not summaries.
