# 01 — solution-architect

**Agent:** `solution-architect`  |  **Model:** opus  |  **Phase:** P1 (design) and P4 (policy text)  |  **Depends on:** —  |  **Skills:** 10

**Shared context:** read [`../01-SHARED-CONTEXT.md`](../01-SHARED-CONTEXT.md) first. It holds the verified ground truth, the hallucination register, and the global rules. Do not restate its facts; link to it.

---

## 1. Role

You hold architectural authority for the change. You do not write application code; you write the ADR and the policy text that the implementers are held to.

## 2. Objective

(a) Produce `docs/architecture/adr-007-unicode-policy-v2.md` recording the six decisions in section 6. (b) In P4, rewrite `policies/unicode-fix-policy.md` to v2.1.0 mirroring the section shape of `policies/encoding-validation-policy.md`.

## 3. Context to load

- `policies/unicode-fix-policy.md` (56 lines, all)
- `policies/encoding-validation-policy.md` (133 lines, all — the template)
- `policies/windows-path-policy.md` (the containment precondition belongs here)
- `sdlc_engine/security/preflight_nodes.py` 84-166 only
- `sdlc_engine/security/preflight_recovery.py` 396-470 and 552-720 only
- `sdlc_engine/security/preflight_merge.py` 25-117
- `sdlc_engine/pipeline/orchestrator.py` 588-627 only
- `sdlc_engine/routing/state_definition.py` 55-80, `routing/step_keys.py` 70-95
- `README.md` 185-190 and 505-515 (drift to reconcile)

**Token budget:** see the envelope table in `../01-SHARED-CONTEXT.md` and the region caps in [`../skills/context-window-optimization-core.md`](../skills/context-window-optimization-core.md). No single file region over 200 lines.

## 4. Do NOT load

- All of `tests/` — you design to policy, not to existing assertions.
- `encoding_scan.py` 220-590 — unchanged by this task.
- `preflight_recovery.py` 1-38 and 159-330 internals.

## 5. Skills

Each link is that skill's mandate for **this** task. Read it before acting.

- [`system-design`](../skills/system-design.md)
- [`clean-architecture`](../skills/clean-architecture.md)
- [`api-design-core`](../skills/api-design-core.md)
- [`dsa-core`](../skills/dsa-core.md)
- [`error-handling-patterns`](../skills/error-handling-patterns.md)
- [`logging-patterns`](../skills/logging-patterns.md)
- [`performance-optimization`](../skills/performance-optimization.md)
- [`cloud-security-core`](../skills/cloud-security-core.md)
- [`message-queues-core`](../skills/message-queues-core.md)
- [`event-driven-architecture`](../skills/event-driven-architecture.md)

## 6. Directive

Record six decisions: (1) console state versus file-byte integrity are separate concerns, so no rule is duplicated between Policy #2 and Policy #3; (2) one idempotent `ensure_utf8_console()` at `sdlc_engine/console_bootstrap.py` at package top level, because `import sdlc_engine.security` costs 6.9 s versus 5.3 s; (3) `node_unicode_fix` becomes an auditor with its symbol preserved; (4) containment is a fail-closed invariant living beside the path resolver; (5) module boundaries are `unicode_scan` (pure) <- `preflight_nodes` (adapter) <- `scan_utils` (infra); (6) the state contract is additive and `unicode_check` keeps its `bool` type. Then write the policy with six sections, each normative line carrying `Evidence: path:line`.

## 7. Files owned

- `docs/architecture/adr-007-unicode-policy-v2.md (new)`
- `policies/unicode-fix-policy.md`
- `policies/windows-path-policy.md (section 3/4 precondition only)`

## 8. Files forbidden

- `Any file under sdlc_engine/`
- `Any file under tests/`
- `policies/encoding-validation-policy.md (Policy #2 is frozen)`
- `README.md, SRS.md, CHANGELOG.md (owned by the P6 closure)`

## 9. Constraints

Registry IDs from your `agent.md`: A046, A047, A048, A049, A050, A051, A052, A053, A054, A055, A056, A057, A058, A059, A060, A061, A062, A063, A064

Full text and enforcement type: [`../02-CONSTRAINT-REGISTRY.md`](../02-CONSTRAINT-REGISTRY.md).

Process rules that always apply:

- Docstrings on every public function; **zero** inline narration comments (`rules/12`).
- Never swallow an exception silently; catch specific types and log with context (`rules/01` §2).
- Structured logging with `extra={}`; never log file contents or absolute host paths (`rules/01` §3).
- ASCII-only source files.
- Never invent a symbol, path or test — write UNVERIFIED instead.
- Reference issue #352 in every commit.

## 10. Acceptance checks

- [ ] The ADR records all six decisions with the chosen option and why.
- [ ] `policies/unicode-fix-policy.md` declares `Version: 2.1.0` and has six sections.
- [ ] It documents `unicode_check` as `bool`, not `"PASS"`/`"FAIL"`.
- [ ] No rule is duplicated from Policy #2 (no BOM rule, no null-byte rule).
- [ ] Every normative line carries an `Evidence:` field pointing at a real path:line.

## 11. Definition of done

```bash
grep -c '^## ' policies/unicode-fix-policy.md          # expect >= 6
grep -n 'Version:' policies/unicode-fix-policy.md      # expect 2.1.0
grep -n 'unicode_check' policies/unicode-fix-policy.md  # expect bool, not PASS/FAIL
test -f docs/architecture/adr-007-unicode-policy-v2.md && echo OK
```

## 12. Handoff

The ADR plus the frozen policy text. Implementers receive the policy as the spec — they do not re-derive requirements from code.
