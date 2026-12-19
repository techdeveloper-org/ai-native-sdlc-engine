# dynamic-routing-supervisor-pattern-core

**Library source:** `claude-global-library/skills/dynamic-routing-supervisor-pattern-core/SKILL.md` (166 lines)
**Status:** active

---

## 1. Mandate for this task

Routing is static and correct as a lookup; do not introduce a supervisor for a fixed pipeline.

## 2. Concrete actions

- The route depends only on `preflight_status` and the user choice.
- The defect is an incomplete table, not the routing style.
- Record the two conditional-edge sites that must stay in sync with node names.
- Add no dynamic dispatch.

## 3. Constraints

Registry IDs: S437, S438, S439, S440, S441, S442

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

Route literals match declared node names.

## 5. Bearing on deferred work

L2 extends the table.
