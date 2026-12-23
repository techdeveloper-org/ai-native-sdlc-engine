# output-contract-core

**Library source:** `claude-global-library/skills/output-contract-core/SKILL.md` (199 lines)
**Used by:** reliability-auditor
**Status:** active

---

## 1. Mandate for this task

Verify each agent's output matches its declared shape before it is accepted downstream.

## 2. Concrete actions

- Each agent file declares the exact output shape it must produce.
- A phase whose output does not match its contract is rejected, not repaired silently.
- A blocked phase reports why; it never fabricates a pass.
- The handoff section of each agent file is the contract the next agent checks.

## 3. Constraints

Registry IDs: S309, S310, S311

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

Each phase output is validated against its declared schema before the next phase starts.

## 5. Bearing on deferred work

Nothing deferred.
