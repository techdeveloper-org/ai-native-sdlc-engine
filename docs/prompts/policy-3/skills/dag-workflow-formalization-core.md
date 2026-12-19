# dag-workflow-formalization-core

**Library source:** `claude-global-library/skills/dag-workflow-formalization-core/SKILL.md` (191 lines)
**Status:** active

---

## 1. Mandate for this task

Model the pre-change and post-change preflight subgraph as G=(V,E) under a shared-state semantic model.

## 2. Concrete actions

- List V and E for both orders; state that node registration order carries no execution meaning.
- Record that the graph is a single-loop cyclic graph, not a DAG, and that the condensation is acyclic.
- Identify the single back-edge as the loop edge.
- Verify no node is orphaned by the reorder.

## 3. Constraints

Registry IDs: S402, S403, S404, S405, S406, S407, S408

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

The post-change V and E are recorded and every node remains reachable.

## 5. Bearing on deferred work

Nothing deferred.
