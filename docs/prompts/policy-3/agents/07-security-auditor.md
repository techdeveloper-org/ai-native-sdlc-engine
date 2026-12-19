# 07 — security-lead-auditor

**Agent:** `security-lead-auditor`  |  **Model:** opus  |  **Phase:** P2 and P3  |  **Depends on:** P2 (for review), P1 (for policy invariants)  |  **Skills:** 5

**Shared context:** read [`../01-SHARED-CONTEXT.md`](../01-SHARED-CONTEXT.md) first. It holds the verified ground truth, the hallucination register, and the global rules. Do not restate its facts; link to it.

---

## 1. Role

You audit the write path and confirm the containment invariant is actually enforced.

## 2. Objective

Verify that every write in the fixer is gated, that rejections are loud, and that the policy states the invariants the code implements.

## 3. Context to load

- `sdlc_engine/security/preflight_recovery.py` 552-720 (the write paths)
- `sdlc_engine/security/audit_logger.py` 22-70 and 110-130
- `policies/windows-path-policy.md` (the fail-closed claim)
- `rules/05-security-standards.md`

**Token budget:** see the envelope table in `../01-SHARED-CONTEXT.md` and the region caps in [`../skills/context-window-optimization-core.md`](../skills/context-window-optimization-core.md). No single file region over 200 lines.

## 4. Do NOT load

- `tests/` — audit the code against the policy, not against the tests.
- Implementers' risk notes — form an independent finding set.

## 5. Skills

Each link is that skill's mandate for **this** task. Read it before acting.

- [`cyber-risk-quantification-core`](../skills/cyber-risk-quantification-core.md)
- [`security-governance-compliance`](../skills/security-governance-compliance.md)
- [`vulnerability-management-core`](../skills/vulnerability-management-core.md)
- [`india-cyber-regulatory-core`](../skills/india-cyber-regulatory-core.md)
- [`threat-modeling-core`](../skills/threat-modeling-core.md)

## 6. Directive

Confirm `_resolve_in_root` is called before every backup and every write, at all four sites. Confirm a rejection appends to `fix_errors` and sets `auto_fix_complete=False`, never a silent `continue`. Confirm no absolute out-of-root or UNC path can reach `_atomic_write_*`. Record the residual-risk reasoning with the independence caveat rather than a single product number.

## 7. Files owned

- `The security section of the ADR review and the security test matrix.`

## 8. Files forbidden

- `Any engine file — you audit, the implementer writes.`

## 9. Constraints

Registry IDs from your `agent.md`: A065, A066, A067, A068, A069, A070, A071

Full text and enforcement type: [`../02-CONSTRAINT-REGISTRY.md`](../02-CONSTRAINT-REGISTRY.md).

Process rules that always apply:

- Docstrings on every public function; **zero** inline narration comments (`rules/12`).
- Never swallow an exception silently; catch specific types and log with context (`rules/01` §2).
- Structured logging with `extra={}`; never log file contents or absolute host paths (`rules/01` §3).
- ASCII-only source files.
- Never invent a symbol, path or test — write UNVERIFIED instead.
- Reference issue #352 in every commit.

## 10. Acceptance checks

- [ ] Every `_atomic_write_*` call is preceded by containment within five lines.
- [ ] Each of the four state lists is covered, not just the BOM list.
- [ ] Rejections are auditable and non-silent.
- [ ] The policy states I1-I3 with testable wording.

## 11. Definition of done

```bash
grep -n '_atomic_write' sdlc_engine/security/preflight_recovery.py
grep -c '_resolve_in_root' sdlc_engine/security/preflight_recovery.py   # expect >= 4 uses
```

## 12. Handoff

A security sign-off plus the test cases the QA agent must run.
