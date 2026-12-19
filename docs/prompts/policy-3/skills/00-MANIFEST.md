# 00 — Skill Manifest

Maps every skill across the 17 selected agents to its status. **No skill is silently dropped**:
an excluded skill stays listed here with its reason.

- **Distinct skills across the 17 agents: 71**
- **Excluded as inapplicable: 9**
- **Applicable, one file each: 62**

Each applicable skill has a file at `skills/<name>.md` with a mandate for this task, concrete
actions anchored to real `file:line`, its registry IDs, an acceptance check, and its bearing on
deferred work.

---

## Shared skills

Several skills are loaded by more than one agent. They have **one** file, not one per agent,
so the mandate cannot drift between agents.

| Skill | Loaded by |
|---|---|
| `logging-patterns` | orchestrator, solution-architect, python-backend-engineer, qa-testing-agent |
| `error-handling-patterns` | orchestrator, solution-architect, python-backend-engineer, qa-testing-agent |
| `dsa-core` | solution-architect, python-backend-engineer, qa-testing-agent |
| `system-design` | orchestrator, solution-architect, python-backend-engineer |
| `api-design-core` | solution-architect, python-backend-engineer, qa-testing-agent |
| `prompt-engineering-core` | orchestrator, prompt-generation-expert |
| `uncertainty-quantification-core` | hallucination-detector, reliability-auditor |
| `langgraph-core` | graph-workflow-design-theory-engineer, graph-orchestration-runtime-engineer |
| `dag-workflow-formalization-core` | graph-workflow-design-theory-engineer, graph-orchestration-runtime-engineer |
| `hierarchical-subgraph-agent-handoff-core` | multi-agent-graph-orchestration-engineer, graph-orchestration-runtime-engineer |
| `json-core` | python-backend-engineer, qa-testing-agent |
| `performance-optimization` | solution-architect, python-backend-engineer, qa-testing-agent |
| `application-security-core` | python-backend-engineer, qa-testing-agent |
| `testing-core` | python-backend-engineer, qa-testing-agent |
| `python-core` | python-backend-engineer, qa-testing-agent |
| `clean-architecture` | solution-architect, python-backend-engineer |
| `event-driven-architecture` | solution-architect, python-backend-engineer |
| `message-queues-core` | solution-architect, python-backend-engineer |

---

## Excluded skills (9)

| Skill | Loaded by | Reason for exclusion |
|---|---|---|
| `docker` | python-backend-engineer | No container artifact is produced or modified by this change. |
| `fastapi-core` | python-backend-engineer | No HTTP routes, Pydantic models or dependency injection in a filesystem preflight guard. |
| `graphql-core` | python-backend-engineer | No GraphQL schema exists in this module. |
| `javascript-core` | qa-testing-agent | The change is Python-only; no JS is read or written. |
| `nosql-core` | python-backend-engineer | No document or key-value store is touched. |
| `payment-integration` | python-backend-engineer | No payment path is involved. |
| `rdbms-core` | python-backend-engineer | No persistence layer is touched. |
| `redis-core` | python-backend-engineer | No cache or distributed state is touched. |
| `typescript-core` | qa-testing-agent | The change is Python-only; no TS is read or written. |

An exclusion is a statement about **this task**, not about the skill's value. Any of these can
return in a follow-up issue that touches its domain.

---

## Applicable skills (62)

| Skill | Primary agent | File |
|---|---|---|
| `agent-loop-lifecycle-core` | harness-engineering-architect | `skills/agent-loop-lifecycle-core.md` |
| `agent-reliability-core` | reliability-auditor | `skills/agent-reliability-core.md` |
| `agent-routing-dispatch-policy-core` | harness-engineering-architect | `skills/agent-routing-dispatch-policy-core.md` |
| `ai-agents-core` | orchestrator-agent | `skills/ai-agents-core.md` |
| `api-design-core` | solution-architect | `skills/api-design-core.md` |
| `application-security-core` | python-backend-engineer | `skills/application-security-core.md` |
| `authentication-core` | python-backend-engineer | `skills/authentication-core.md` |
| `checkpointing-persistence-architecture-core` | graph-orchestration-runtime-engineer | `skills/checkpointing-persistence-architecture-core.md` |
| `clean-architecture` | solution-architect | `skills/clean-architecture.md` |
| `cloud-security-core` | solution-architect | `skills/cloud-security-core.md` |
| `code-quality-math-foundations-core` | refactoring-strategist | `skills/code-quality-math-foundations-core.md` |
| `context-faithfulness-core` | context-faithfulness-engineer | `skills/context-faithfulness-core.md` |
| `context-window-optimization-core` | context-engineering-agent | `skills/context-window-optimization-core.md` |
| `cyber-risk-quantification-core` | security-lead-auditor | `skills/cyber-risk-quantification-core.md` |
| `dag-workflow-formalization-core` | graph-workflow-design-theory-engineer | `skills/dag-workflow-formalization-core.md` |
| `differential-context-routing-core` | context-engineering-agent | `skills/differential-context-routing-core.md` |
| `dynamic-routing-supervisor-pattern-core` | multi-agent-graph-orchestration-engineer | `skills/dynamic-routing-supervisor-pattern-core.md` |
| `error-handling-patterns` | orchestrator-agent | `skills/error-handling-patterns.md` |
| `event-driven-architecture` | solution-architect | `skills/event-driven-architecture.md` |
| `fan-out-fan-in-synchronization-core` | multi-agent-graph-orchestration-engineer | `skills/fan-out-fan-in-synchronization-core.md` |
| `gate-calibration-scoring-core` | harness-engineering-architect | `skills/gate-calibration-scoring-core.md` |
| `graph-cycle-taxonomy-loop-delegation-core` | graph-workflow-design-theory-engineer | `skills/graph-cycle-taxonomy-loop-delegation-core.md` |
| `graph-observability-error-handling-core` | graph-orchestration-runtime-engineer | `skills/graph-observability-error-handling-core.md` |
| `graph-orchestration-framework-comparison-core` | graph-orchestration-runtime-engineer | `skills/graph-orchestration-framework-comparison-core.md` |
| `hallucination-detection-core` | hallucination-detector | `skills/hallucination-detection-core.md` |
| `hierarchical-subgraph-agent-handoff-core` | multi-agent-graph-orchestration-engineer | `skills/hierarchical-subgraph-agent-handoff-core.md` |
| `human-in-the-loop-interrupt-resume-core` | graph-orchestration-runtime-engineer | `skills/human-in-the-loop-interrupt-resume-core.md` |
| `india-cyber-regulatory-core` | security-lead-auditor | `skills/india-cyber-regulatory-core.md` |
| `json-core` | python-backend-engineer | `skills/json-core.md` |
| `langgraph-core` | graph-workflow-design-theory-engineer | `skills/langgraph-core.md` |
| `logging-patterns` | orchestrator-agent | `skills/logging-patterns.md` |
| `loop-composition-core` | loop-engineering-architect | `skills/loop-composition-core.md` |
| `loop-engineering-core` | loop-engineering-architect | `skills/loop-engineering-core.md` |
| `loop-pattern-selection-core` | loop-engineering-architect | `skills/loop-pattern-selection-core.md` |
| `message-queues-core` | solution-architect | `skills/message-queues-core.md` |
| `multi-agent-context-isolation-core` | context-engineering-agent | `skills/multi-agent-context-isolation-core.md` |
| `multi-agent-cycle-safety-deadlock-core` | multi-agent-graph-orchestration-engineer | `skills/multi-agent-cycle-safety-deadlock-core.md` |
| `multi-objective-cost-optimization-core` | harness-engineering-architect | `skills/multi-objective-cost-optimization-core.md` |
| `mutation-testing-core` | unit-testing-specialist | `skills/mutation-testing-core.md` |
| `output-contract-core` | reliability-auditor | `skills/output-contract-core.md` |
| `performance-optimization` | solution-architect | `skills/performance-optimization.md` |
| `prompt-engineering-core` | orchestrator-agent | `skills/prompt-engineering-core.md` |
| `prompt-generation-core` | prompt-generation-expert | `skills/prompt-generation-core.md` |
| `property-based-testing-core` | unit-testing-specialist | `skills/property-based-testing-core.md` |
| `python-core` | python-backend-engineer | `skills/python-core.md` |
| `python-design-patterns-core` | python-backend-engineer | `skills/python-design-patterns-core.md` |
| `rag-faithfulness-core` | context-faithfulness-engineer | `skills/rag-faithfulness-core.md` |
| `refactoring-prioritization-core` | refactoring-strategist | `skills/refactoring-prioritization-core.md` |
| `retry-backoff-circuit-breaker-core` | harness-engineering-architect | `skills/retry-backoff-circuit-breaker-core.md` |
| `security-governance-compliance` | security-lead-auditor | `skills/security-governance-compliance.md` |
| `self-consistency-core` | context-faithfulness-engineer | `skills/self-consistency-core.md` |
| `shift-left-testing-core` | unit-testing-specialist | `skills/shift-left-testing-core.md` |
| `state-merge-reduce-semantics-core` | graph-workflow-design-theory-engineer | `skills/state-merge-reduce-semantics-core.md` |
| `stop-condition-budget-control-core` | harness-engineering-architect | `skills/stop-condition-budget-control-core.md` |
| `system-design` | solution-architect | `skills/system-design.md` |
| `testing-core` | python-backend-engineer | `skills/testing-core.md` |
| `threat-modeling-core` | security-lead-auditor | `skills/threat-modeling-core.md` |
| `tool-call-mediation-core` | harness-engineering-architect | `skills/tool-call-mediation-core.md` |
| `uncertainty-quantification-core` | hallucination-detector | `skills/uncertainty-quantification-core.md` |
| `unit-testing-core` | unit-testing-specialist | `skills/unit-testing-core.md` |
| `vulnerability-management-core` | security-lead-auditor | `skills/vulnerability-management-core.md` |

---

## Skills whose mandate is advisory only

These skills load into agents, but the work they constrain is **deferred** to a named issue.
Their files still record the obligation, so the follow-up issue inherits it rather than
rediscovering it.

| Skill | Deferred to |
|---|---|
| `loop-engineering-core`, `loop-composition-core`, `loop-pattern-selection-core` | L1 |
| `agent-loop-lifecycle-core`, `tool-call-mediation-core`, `stop-condition-budget-control-core`, `retry-backoff-circuit-breaker-core`, `agent-routing-dispatch-policy-core`, `gate-calibration-scoring-core`, `multi-objective-cost-optimization-core` | L1 / L2 |
| `checkpointing-persistence-architecture-core`, `human-in-the-loop-interrupt-resume-core` | L1 / L2 |
| `multi-agent-cycle-safety-deadlock-core` | L1 |

---

## Validation

```bash
# every applicable skill has a file
ls docs/prompts/policy-3/skills/*.md | grep -v 00-MANIFEST | wc -l    # expect 62

# every file is non-empty and has all five sections
for f in docs/prompts/policy-3/skills/*.md; do
  [ "$(basename "$f")" = "00-MANIFEST.md" ] && continue
  for h in "## 1. Mandate" "## 2. Concrete actions" "## 3. Constraints" "## 4. Acceptance" "## 5. Bearing"; do
    grep -q "$h" "$f" || echo "MISSING '$h' in $f"
  done
done
# expect: no output
```
