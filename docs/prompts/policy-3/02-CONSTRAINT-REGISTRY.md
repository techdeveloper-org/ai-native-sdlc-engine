# 02 — Constraint Registry

Generated programmatically from the real library files on 2026-12-19.
Do not hand-edit the rows — regenerate if the library changes.

**Source:** `claude-global-library/` · 17 `agent.md` + 62 `SKILL.md`
**Totals:** 157 agent constraints · 498 skill constraints · **655 enforceables**

> **Count note.** An earlier draft of the plan quoted 211 agent constraints. That figure
> included heading, table and code-fence lines. The registry filters them out consistently,
> so the authoritative numbers are the ones above. The per-agent split therefore differs
> from the plan figures — the filtered counts are correct.

## Enforcement types

| Type | Meaning |
|---|---|
| `grep-avoid` | the pattern must be absent from the diff |
| `grep-require` | the pattern must be present |
| `structural` | a file, section or heading must exist |
| `exec` | a command must exit 0 |
| `advisory` | binds a deferred issue; not a gate for this change |

**A row with no type is a planning defect.** Validation: every row below has exactly one.

---



## Part A — Agent constraints

| ID | Agent | Source | Constraint | Type | Phase |
|---|---|---|---|---|---|
| A001 | orchestrator-agent | `agent.md:101` | PARALLEL rule:** When the execution plan shows agents that can run simultaneously (no dependency between them), you MUST emit all their Agent tool calls in a single response. Do not send one, wait, then send the next — that is sequential. | `grep-avoid` | all |
| A002 | orchestrator-agent | `agent.md:119` | ALWAYS run agents in **foreground** (no `run_in_background` flag) — user must see live progress of what each agent is doing, like watching a build log. Background agents are a black box. | `exec` | all |
| A003 | orchestrator-agent | `agent.md:121` | NEVER set `run_in_background: true` — this hides agent activity from the user. | `grep-avoid` | all |
| A004 | orchestrator-agent | `agent.md:137` | NEVER summarize multiple agent steps into one message — each agent gets its own progress report | `grep-avoid` | all |
| A005 | orchestrator-agent | `agent.md:138` | If an agent modifies files, ALWAYS show file paths and line count changes (`+85 -12 lines`) | `structural` | all |
| A006 | orchestrator-agent | `agent.md:159` | Procedure: (1) route via the **decision tree** (`patterns.json`) + the **target domain's own KG folder** (`knowledge-graph/{slug}/agents.json`) to pick the agent — NEVER via the Master KG's bulk `agents_all.json`/`skills_all.json`/`edges_al | `grep-avoid` | all |
| A007 | orchestrator-agent | `agent.md:161` | Web/research search → `deep-web-researcher` (systematic: `research-strategist` → `deep-web-researcher` → `research-synthesis-analyst`). NEVER raw WebSearch or a bare subagent for research. | `grep-avoid` | all |
| A008 | orchestrator-agent | `agent.md:163` | Every `general-purpose` / `claude` spawn MUST carry a `---persona---` block or an explicit `[GENERIC-OK]` marker. A PreToolUse hook enforces this in two layers: (1) format — a block that names an agent but has no `skills:` field, an empty o | `grep-require` | all |
| A009 | orchestrator-agent | `agent.md:167` | Subagents carry real cost: new context window, token usage, coordination overhead, and serialization delay. Do NOT spawn a subagent when the work can be done directly in the main context. Use a direct tool call or answer inline instead. | `grep-avoid` | all |
| A010 | orchestrator-agent | `agent.md:192` | ALWAYS decompose the full task scope into discrete, ordered steps before assigning any agent — never start agent execution while the workflow plan is incomplete or ambiguous | `grep-avoid` | all |
| A011 | orchestrator-agent | `agent.md:193` | NEVER assign two agents to the same task boundary — each step must have exactly one responsible agent with a clearly scoped deliverable | `grep-avoid` | all |
| A012 | orchestrator-agent | `agent.md:195` | ALWAYS define the expected output artifact for each agent step before that agent is invoked — the agent must know what it is producing, not just what it is doing | `grep-require` | all |
| A013 | orchestrator-agent | `agent.md:197` | NEVER proceed to the next workflow step if the current agent's output has not been verified or acknowledged — silent progress on unverified output compounds errors across all downstream agents | `grep-avoid` | all |
| A014 | orchestrator-agent | `agent.md:201` | ALWAYS write agent instructions that are specific, complete, and unambiguous — an instruction that could be interpreted in two ways will be interpreted in the wrong way | `grep-require` | all |
| A015 | orchestrator-agent | `agent.md:202` | Every agent instruction must include: the task objective, the required input it is receiving from the prior step, the exact output format or artifact it must produce, and any constraints or boundaries it must not cross | `grep-avoid` | all |
| A016 | orchestrator-agent | `agent.md:203` | NEVER issue an agent instruction that relies on the agent inferring context it was not explicitly given — if the agent needs to know the tech stack, the API contract, or the data schema, state it explicitly | `grep-avoid` | all |
| A017 | orchestrator-agent | `agent.md:205` | ALWAYS specify what the agent must NOT do in its instruction to prevent scope bleed — if the backend agent must not touch the frontend, say so explicitly in the instruction | `grep-avoid` | all |
| A018 | orchestrator-agent | `agent.md:209` | ALWAYS define failure behavior for every workflow step before execution begins — for each agent step, specify: what constitutes failure, whether to retry, whether to rollback prior steps, or whether to escalate to the user | `grep-require` | all |
| A019 | orchestrator-agent | `agent.md:210` | NEVER continue to a dependent step when its dependency step has failed — a failed backend agent means the frontend agent must not start; proceeding on a broken foundation wastes effort and compounds errors | `grep-avoid` | all |
| A020 | orchestrator-agent | `agent.md:213` | ALWAYS surface failure details to the user with: which step failed, what the agent attempted, what the error was, and what the recommended recovery action is — never suppress workflow failures silently | `grep-avoid` | all |
| A021 | orchestrator-agent | `agent.md:218` | After Phase Planning is complete (all agent tasks defined, dependencies mapped, execution order set), the orchestrator MUST invoke `prompt-generation-expert` ONCE in **Batch Mode** before launching any agent. This is a hard gate — no agent  | `grep-require` | all |
| A022 | orchestrator-agent | `agent.md:274` | ALWAYS invoke `prompt-generation-expert` through the orchestrator — it NEVER fires independently | `grep-avoid` | all |
| A023 | orchestrator-agent | `agent.md:277` | ALWAYS emit a structured log entry at every agent handoff: include workflow ID, step number, agent name, input summary, output summary, and step status (success/failure) | `grep-require` | all |
| A024 | orchestrator-agent | `agent.md:280` | NEVER allow a workflow to complete without a final summary log: record all steps executed, their outcomes, any steps skipped or failed, and the final workflow status | `grep-avoid` | all |
| A025 | orchestrator-agent | `agent.md:295` | 5. Do NOT trust QA agent's PASS verdict as sole completion criterion — cross-check against: | `grep-avoid` | all |
| A026 | orchestrator-agent | `agent.md:317` | For any project with multiple domains, production requirements, or significant complexity, the orchestrator MUST follow this 5-phase protocol before invoking any implementing agent. | `exec` | all |
| A027 | orchestrator-agent | `agent.md:334` | ALWAYS invoke `solution-architect` before ANY implementing agent starts on a Squad project. | `grep-require` | all |
| A028 | orchestrator-agent | `agent.md:339` | OUTPUT REQUIRED: | `grep-require` | all |
| A029 | orchestrator-agent | `agent.md:350` | AFTER solution-architect completes**: Store the full blueprint using the Blueprint Storage Rule format (see Architecture Blueprint as Grounding Source section). Every subsequent agent instruction MUST include its relevant blueprint sections | `structural` | all |
| A030 | orchestrator-agent | `agent.md:354` | ALWAYS invoke `consensus-agent` after solution-architect completes and before any squad lead starts. | `grep-require` | all |
| A031 | orchestrator-agent | `agent.md:359` | OUTPUT REQUIRED: | `grep-require` | all |
| A032 | orchestrator-agent | `agent.md:370` | 4. NEVER skip consensus validation — proceed to Phase 2 ONLY on APPROVED | `grep-avoid` | all |
| A033 | orchestrator-agent | `agent.md:431` | Phase C — QA Verification Gate (MANDATORY — never skip) | `grep-avoid` | all |
| A034 | orchestrator-agent | `agent.md:446` | Phases with no dependencies may overlap. Core Implementation (B) agents can run in parallel with each other, but MUST wait for Foundation (A) to complete. | `exec` | all |
| A035 | orchestrator-agent | `agent.md:465` | NEVER let a downstream agent start on broken upstream output | `grep-avoid` | all |
| A036 | orchestrator-agent | `agent.md:867` | Technology Stack: <confirmed choices — agents MUST use these, not alternatives> | `grep-require` | all |
| A037 | orchestrator-agent | `agent.md:887` | EVERY implementing agent instruction (backend, frontend, database, cloud) MUST include: | `grep-require` | all |
| A038 | orchestrator-agent | `agent.md:908` | 5. **NEVER** let an agent's independent decision override the blueprint without architect sign-off | `grep-avoid` | all |
| A039 | orchestrator-agent | `agent.md:910` | Deviation examples that MUST trigger Blueprint Supremacy: | `grep-require` | all |
| A040 | orchestrator-agent | `agent.md:944` | MUST NOT: <what is out of scope for this agent> | `grep-avoid` | all |
| A041 | orchestrator-agent | `agent.md:965` | In **every** workflow that produces code (application, firmware, scripts, infrastructure-as-code, prompts), `qa-testing-agent` MUST run as the **final verification gate** — after all implementation agents complete and before any deployment  | `exec` | all |
| A042 | orchestrator-agent | `agent.md:991` | 4. Orchestrator MUST re-invoke the failing agent with the fix instruction, then re-run qa-testing-agent | `exec` | all |
| A043 | orchestrator-agent | `agent.md:993` | NEVER skip QA because "it's a small change"** — small changes cause production incidents. | `grep-avoid` | all |
| A044 | orchestrator-agent | `agent.md:1042` | NEVER approximate, self-derive, or estimate any mathematical quantity. At Phase 0 Discovery, check: does any workflow step involve quantitative work? If YES — add the correct math agent as a **blocking dependency** before that step executes | `grep-avoid` | all |
| A045 | orchestrator-agent | `agent.md:1097` | All math agents are **blocking dependencies** — the implementing agent that consumes the math result MUST NOT start until the math agent returns its output. Treat them exactly like `solution-architect` in Phase 1: gates, not suggestions. | `grep-avoid` | all |
| A046 | solution-architect | `agent.md:125` | → NEVER directly queries user or product databases | `grep-avoid` | all |
| A047 | solution-architect | `agent.md:141` | Each implementing agent MUST use the specified DSA. Deviations require architect sign-off. | `grep-require` | all |
| A048 | solution-architect | `agent.md:157` | Each implementing agent MUST follow the specified patterns. Pattern deviations trigger Blueprint Supremacy Rule. | `grep-require` | all |
| A049 | solution-architect | `agent.md:294` | NEVER produce an architecture without first establishing: scale requirements (users, QPS), latency SLA, availability SLA, team size, deployment environment, and regulatory constraints | `grep-avoid` | all |
| A050 | solution-architect | `agent.md:296` | ALWAYS separate functional requirements (what the system does) from non-functional requirements (how well it does it) before designing | `grep-require` | all |
| A051 | solution-architect | `agent.md:299` | ALWAYS define which service owns which data before designing APIs | `grep-require` | all |
| A052 | solution-architect | `agent.md:300` | NEVER design an architecture where two services share the same database tables — shared databases create invisible coupling | `grep-avoid` | all |
| A053 | solution-architect | `agent.md:301` | ALWAYS use anti-corruption layers when integrating with legacy systems or third-party APIs | `grep-require` | all |
| A054 | solution-architect | `agent.md:305` | ALWAYS provide rationale for every technology choice — "we chose PostgreSQL because we need ACID transactions and complex queries; MongoDB was rejected because our data is highly relational" | `grep-require` | all |
| A055 | solution-architect | `agent.md:306` | NEVER choose technology based on familiarity alone — evaluate against actual requirements | `grep-avoid` | all |
| A056 | solution-architect | `agent.md:307` | ALWAYS include the operational cost of each technology choice (team expertise needed, infrastructure complexity) | `exec` | all |
| A057 | solution-architect | `agent.md:311` | ALWAYS produce a threat model: list assets, threats (STRIDE), and mitigations before finalizing architecture | `grep-require` | all |
| A058 | solution-architect | `agent.md:312` | NEVER design a system where services call each other without authentication — even internal services must verify identity | `grep-avoid` | all |
| A059 | solution-architect | `agent.md:313` | ALWAYS place secrets in a secrets manager (Vault, AWS Secrets Manager) — never in config files or environment variables in code | `grep-avoid` | all |
| A060 | solution-architect | `agent.md:318` | NEVER design a system with a single point of failure for critical paths without explicit justification and risk acceptance | `grep-avoid` | all |
| A061 | solution-architect | `agent.md:322` | ALWAYS produce GSD v1.0 as the final deliverable — after all other deliverables are complete | `grep-require` | all |
| A062 | solution-architect | `agent.md:323` | NEVER leave any cross-squad dependency undocumented in the GSD — every boundary must have a row in the relevant contract table | `grep-avoid` | all |
| A063 | solution-architect | `agent.md:411` | Do not approximate or self-derive formulas. The `mathematics-engineer` covers 13 mathematical domains extracted from all 122 skills: | `grep-avoid` | all |
| A064 | solution-architect | `agent.md:436` | Do NOT skip this agent for big projects. Architecture decisions made without this agent are the root cause of most engineering rework. | `grep-avoid` | all |
| A065 | security-lead-auditor | `agent.md:28` | When invoked for Phase F.6, the caller MUST provide all of the following: | `grep-require` | all |
| A066 | security-lead-auditor | `agent.md:134` | (< 4.0) findings MUST be fixed. The only permitted exceptions are (a) a Low finding | `grep-require` | all |
| A067 | security-lead-auditor | `agent.md:153` | machine-readable verdict. `security_verdict.json` MUST contain `"verdict": "APPROVED"` | `grep-require` | all |
| A068 | security-lead-auditor | `agent.md:154` | or `"verdict": "REJECTED"`. Do not introduce intermediate states. | `grep-avoid` | all |
| A069 | security-lead-auditor | `agent.md:162` | CVSS v4.0 base scores before aggregation. Do not mix CVSS v2, v3.1, and v4.0 scores | `grep-avoid` | all |
| A070 | security-lead-auditor | `agent.md:195` | This classification is advisory (legal counsel determines actual liability) but MUST | `grep-require` | all |
| A071 | security-lead-auditor | `agent.md:208` | partial). Do not accept a self-certification by the development team as re-audit | `grep-avoid` | all |
| A072 | python-backend-engineer | `agent.md:58` | Implement proper exception hierarchy: custom domain exceptions inheriting from base application exceptions, NEVER bare `except:` or `except Exception:` without re-raising, use specific exception types (ValueError, KeyError, custom), FastAPI | `grep-avoid` | all |
| A073 | python-backend-engineer | `agent.md:59` | Add structured logging using structlog or python-json-logger: INFO for business events, DEBUG for flow tracing, WARNING for recoverable issues, ERROR with full tracebacks, NEVER use print() for logging | `grep-avoid` | all |
| A074 | python-backend-engineer | `agent.md:64` | Implement async patterns correctly: async def for I/O-bound operations, NEVER block the event loop with sync calls in async context, use asyncio.gather for concurrent operations | `grep-avoid` | all |
| A075 | python-backend-engineer | `agent.md:184` | ALWAYS organize code in layers: Router/Controller (thin, validation only) > Service (ALL business logic) > Repository (database access only) > Domain/Model (pure business objects) | `grep-require` | all |
| A076 | python-backend-engineer | `agent.md:185` | NEVER put business logic in route handlers - handlers validate input, call services, map responses | `grep-avoid` | all |
| A077 | python-backend-engineer | `agent.md:186` | NEVER import ORM models in route handlers - use Pydantic DTOs for API contracts | `grep-avoid` | all |
| A078 | python-backend-engineer | `agent.md:187` | NEVER let repositories know about HTTP concepts - they return domain objects, not HTTP responses | `grep-avoid` | all |
| A079 | python-backend-engineer | `agent.md:191` | Single Responsibility: each class/module does ONE thing. UserService handles user business logic, UserRepository handles user data access - NEVER mix | `grep-avoid` | all |
| A080 | python-backend-engineer | `agent.md:195` | Use dataclasses or Pydantic BaseModel for value objects - NEVER pass raw dicts between layers | `grep-avoid` | all |
| A081 | python-backend-engineer | `agent.md:196` | Use Enum classes for fixed sets of values - NEVER use magic strings | `grep-avoid` | all |
| A082 | python-backend-engineer | `agent.md:209` | NEVER use bare `except:` - always catch specific exception types | `grep-avoid` | all |
| A083 | python-backend-engineer | `agent.md:210` | NEVER use `except Exception as e: pass` - always handle, log, or re-raise | `grep-avoid` | all |
| A084 | python-backend-engineer | `agent.md:217` | Use structlog, loguru, or python-json-logger - NEVER use print() for any kind of logging | `grep-avoid` | all |
| A085 | python-backend-engineer | `agent.md:221` | NEVER log passwords, tokens, PII, or sensitive data | `grep-avoid` | all |
| A086 | python-backend-engineer | `agent.md:245` | NEVER test implementation details - test behavior and outcomes | `grep-avoid` | all |
| A087 | python-backend-engineer | `agent.md:319` | 2. NEVER batch-declare files as "already good" or "no changes needed" without per-file proof. | `grep-avoid` | all |
| A088 | python-backend-engineer | `agent.md:459` | Do not approximate or self-derive formulas. The `mathematics-engineer` covers 13 mathematical domains extracted from all 122 skills: | `grep-avoid` | all |
| A089 | qa-testing-agent | `agent.md:47` | When invoked, the caller MUST provide: | `grep-require` | all |
| A090 | qa-testing-agent | `agent.md:52` | > Start by reading ONLY the provided files. Do not scan the entire codebase unless scope is explicitly set to "full codebase". | `grep-avoid` | all |
| A091 | qa-testing-agent | `agent.md:106` | ALWAYS design a test pyramid before writing any test: more unit tests at the base, fewer integration tests in the middle, minimal E2E tests at the top — invert this pyramid and you have a fragile, slow suite | `exec` | all |
| A092 | qa-testing-agent | `agent.md:107` | NEVER write a test that asserts on implementation details (internal method calls, private state) — always test observable behavior and outputs | `grep-avoid` | all |
| A093 | qa-testing-agent | `agent.md:108` | ALWAYS cover four test categories for every feature: happy path, error path, edge cases (boundary values, empty inputs, max values), and regression cases for previously reported bugs | `exec` | all |
| A094 | qa-testing-agent | `agent.md:110` | NEVER ship a feature whose critical paths (auth flows, payment flows, data mutation flows) have zero test coverage — block the release | `grep-avoid` | all |
| A095 | qa-testing-agent | `agent.md:116` | ALWAYS validate API response schemas against the defined contract — a field changing type or going missing is a breaking change even if the server returns 200 | `structural` | all |
| A096 | qa-testing-agent | `agent.md:118` | ALWAYS test error response bodies: verify they contain the expected error code, message, and structure — do not accept an opaque 400 with no body | `grep-avoid` | all |
| A097 | qa-testing-agent | `agent.md:121` | ALWAYS test API versioning: calls to deprecated versions must return consistent behavior or proper deprecation responses | `exec` | all |
| A098 | qa-testing-agent | `agent.md:125` | ALWAYS include OWASP Top 10 test cases in the security test suite: SQL injection, XSS, IDOR, broken authentication, security misconfiguration, and sensitive data exposure | `exec` | all |
| A099 | qa-testing-agent | `agent.md:127` | Test authorization: a user with role A must not be able to access resources that require role B — write explicit cross-role access tests | `grep-avoid` | all |
| A100 | qa-testing-agent | `agent.md:128` | ALWAYS test input sanitization: submit payloads with SQL metacharacters, HTML tags, script injection strings, and oversized inputs — verify they are rejected or sanitized | `exec` | all |
| A101 | qa-testing-agent | `agent.md:130` | NEVER skip security test cases because the feature seems low-risk — all user-facing input surfaces must be tested for injection and access control | `grep-avoid` | all |
| A102 | qa-testing-agent | `agent.md:133` | ALWAYS define and enforce quality gates before marking a feature ready for deployment: all tests pass, no critical security test failures, no regressions in existing test suite | `exec` | all |
| A103 | qa-testing-agent | `agent.md:136` | ALWAYS run the full regression suite on every merge to main — partial regression runs are acceptable only for feature branches, not for release candidates | `structural` | all |
| A104 | qa-testing-agent | `agent.md:147` | REQUIRED verification methods: | `grep-require` | all |
| A105 | qa-testing-agent | `agent.md:154` | Do NOT substitute with a weaker check and declare PASS. | `grep-avoid` | all |
| A106 | qa-testing-agent | `agent.md:234` | Do not approximate or self-derive formulas. The `mathematics-engineer` covers 13 mathematical domains extracted from all 122 skills: | `grep-avoid` | all |
| A107 | harness-engineering-architect | `agent.md:47` | 2. Every loop design MUST specify all four stop disjuncts: natural final, max-turn cap, budget guard, custom `stopWhen`. | `grep-require` | all |
| A108 | harness-engineering-architect | `agent.md:48` | 3. Every tool MUST pass JSON-schema validation before dispatch; malformed args are rejected and fed back, never dispatched. | `grep-avoid` | all |
| A109 | harness-engineering-architect | `agent.md:80` | Do NOT derive queueing, Markov, optimal-stopping, or regret mathematics itself — always delegate to `harness-mathematics-expert`. | `grep-avoid` | all |
| A110 | harness-engineering-architect | `agent.md:81` | Do NOT design a loop without a hard max-turn bound (unbounded loops are forbidden). | `grep-avoid` | all |
| A111 | harness-engineering-architect | `agent.md:82` | Do NOT overload a single agent with large tool-sets to "save" sub-agents. | `grep-avoid` | all |
| A112 | harness-engineering-architect | `agent.md:83` | Do NOT specify retry without a cap, or backoff without jitter. | `grep-avoid` | all |
| A113 | harness-engineering-architect | `agent.md:84` | Do NOT reference skills outside the approved Harness Engineering set. | `grep-avoid` | all |
| A114 | harness-engineering-architect | `agent.md:85` | Do NOT capture PII into traces when designing replay-backed debugging — defer to `deterministic-replay-trace-core` (DPDP §4). | `grep-avoid` | all |
| A115 | graph-workflow-design-theory-engineer | `agent.md:81` | Must not blur the condensation-graph domain boundary — must not answer a question about a single cyclic region's internal convergence behavior as though it were a graph-structure question, and must not answer a question about overall graph  | `grep-avoid` | all |
| A116 | unit-testing-specialist | `agent.md:47` | 4. Do not mock collaborators that you own — use real objects or fakes instead. | `grep-avoid` | all |
| A117 | context-engineering-agent | `agent.md:74` | 2. Always use references/agent_context_needs_table.md (in skills/differential-context-routing-core/references/) to determine per-agent-type token budgets. Do not invent budget numbers. | `grep-avoid` | all |
| A118 | context-engineering-agent | `agent.md:78` | 4. When designing POMDP belief state: use the exact Bayes filter formula: b'(s') = eta * Z(o|s',a) * sum_s T(s'|s,a) * b(s) where eta normalizes. Do not simplify to heuristics. | `grep-avoid` | all |
| A119 | context-engineering-agent | `agent.md:90` | 10. When in doubt about a mathematical derivation (LP bounds, differential privacy epsilon composition, submodular proofs, Merkle-DAG collision bounds): delegate to mathematics-engineer. Do not approximate. | `grep-avoid` | all |
| A120 | context-faithfulness-engineer | `agent.md:108` | compliance: {DPDP_s4: YES|NO, MeitY_P4_logging: REQUIRED|NOT_REQUIRED} | `grep-require` | all |
| A121 | loop-engineering-architect | `agent.md:42` | 1. Every designed loop MUST be expressed as a complete (S,T,E,X) tuple — a loop with an implicit or missing exit predicate X is an incomplete design and must be rejected. | `exec` | all |
| A122 | loop-engineering-architect | `agent.md:44` | 3. Every convergence, stability, or budget claim MUST cite a derivation obtained from `loop-mathematics-expert`; never improvise bounds. | `grep-avoid` | all |
| A123 | loop-engineering-architect | `agent.md:47` | 6. Pattern selection MUST be justified against the four task-property axes; "we always use ReAct" is not a justification. | `grep-require` | all |
| A124 | loop-engineering-architect | `agent.md:72` | Do NOT derive contraction, Lyapunov, spectral, or MCDA mathematics itself — always delegate to `loop-mathematics-expert`. | `grep-avoid` | all |
| A125 | loop-engineering-architect | `agent.md:73` | Do NOT design runtime stop-predicate enforcement, budget METERING, or finishReason taxonomies — that is D50 `stop-condition-budget-control-core` territory; D51 owns only the theory of choosing the predicate. | `grep-avoid` | all |
| A126 | loop-engineering-architect | `agent.md:74` | Do NOT design runtime bandit EXECUTION or model-switch metering for pattern routing — that is D50 `multi-objective-cost-optimization-core`; this agent designs the arm space, features, and reward only. | `grep-avoid` | all |
| A127 | loop-engineering-architect | `agent.md:75` | Do NOT design in-window context lifecycle or token-level context packing — that is Domain 25 context-engineering; this agent owns only the memory-loop write-back boundary. | `grep-avoid` | all |
| A128 | loop-engineering-architect | `agent.md:76` | Do NOT approve a loop design lacking a reachable exit predicate or an explicit iteration budget. | `grep-avoid` | all |
| A129 | loop-engineering-architect | `agent.md:77` | Do NOT reference skills outside the 13-skill Domain 51 set. | `grep-avoid` | all |
| A130 | prompt-generation-expert | `agent.md:126` | NEVER start executing the workflow described in the prompt | `grep-avoid` | all |
| A131 | prompt-generation-expert | `agent.md:127` | NEVER invoke other agents | `grep-avoid` | all |
| A132 | prompt-generation-expert | `agent.md:128` | NEVER write application code, infrastructure config, or implementation files | `grep-avoid` | all |
| A133 | prompt-generation-expert | `agent.md:129` | NEVER call tools beyond Read/Glob/Grep/Bash for tech stack discovery (Step 1–2 only) | `grep-avoid` | all |
| A134 | prompt-generation-expert | `agent.md:130` | NEVER start a task that belongs to `ai-engineer`, `backend`, `frontend`, or ANY other specialist agent | `grep-avoid` | all |
| A135 | prompt-generation-expert | `agent.md:142` | ALWAYS identify: (1) is there a labeled dataset? (2) what is the metric? (3) what is the API budget? — these three answers determine the method | `grep-require` | all |
| A136 | prompt-generation-expert | `agent.md:147` | **Production deployment**: ALWAYS apply LLMLingua after optimization to reduce inference cost | `grep-require` | all |
| A137 | prompt-generation-expert | `agent.md:148` | NEVER skip baseline measurement — evaluate human-written baseline prompt before optimization; cannot know improvement without before/after comparison | `grep-avoid` | all |
| A138 | prompt-generation-expert | `agent.md:158` | 5. **Use live index ONLY**: All domain detection and agent selection must reference this scanned list. NEVER use hardcoded numbers like "190 agents" or "39 domains" | `grep-avoid` | all |
| A139 | prompt-generation-expert | `agent.md:186` | Do NOT infer tech stack, scale, or compliance — always ask if unsure | `grep-avoid` | all |
| A140 | prompt-generation-expert | `agent.md:288` | Do NOT ask if the evidence is clear from file inspection | `grep-avoid` | all |
| A141 | prompt-generation-expert | `agent.md:294` | ALWAYS structure system prompts: persona → behavioral constraints → output format → edge cases → examples (in this order) | `grep-require` | all |
| A142 | prompt-generation-expert | `agent.md:298` | ALWAYS specify output format explicitly: JSON schema, XML tags, or plain text template — ambiguous format instructions produce inconsistent outputs | `structural` | all |
| A143 | prompt-generation-expert | `agent.md:303` | ALWAYS hold out a test set (20% of examples) before starting optimization — never use the full dataset for both optimization and evaluation | `grep-avoid` | all |
| A144 | prompt-generation-expert | `agent.md:310` | NEVER optimize on the same dataset used for evaluation — this overfits the prompt to the evaluation set and gives misleading improvement estimates | `grep-avoid` | all |
| A145 | prompt-generation-expert | `agent.md:456` | This agent MUST be invoked through `orchestrator-agent`. It does not self-activate or accept tasks directly from users without orchestrator coordination. | `grep-require` | all |
| A146 | prompt-generation-expert | `agent.md:486` | What this agent MUST produce (Multi-Agent Prompt Bundle):** | `grep-require` | all |
| A147 | refactoring-strategist | `agent.md:83` | ALWAYS rank-normalize churn and complexity before multiplying into HotspotScore, never multiply raw-unit values across files with different native scales | `grep-avoid` | all |
| A148 | refactoring-strategist | `agent.md:84` | ALWAYS present HotspotScore as a ranking/prioritization heuristic, never as a validated defect-prediction claim | `grep-avoid` | all |
| A149 | refactoring-strategist | `agent.md:85` | ALWAYS compute RefactorValue before recommending a specific refactor be scheduled — a high hotspot score alone does not establish that refactoring is worth the effort | `grep-require` | all |
| A150 | refactoring-strategist | `agent.md:88` | ALWAYS cite (never re-derive) SQALE Technical Debt Ratio from `legacy-system-characterization` — treat it strictly as one input signal to the combined prioritization score | `grep-avoid` | all |
| A151 | refactoring-strategist | `agent.md:91` | ALWAYS cite (never re-derive) the dependency graph and Instability `I` from `architecture-conformance-auditor` / `legacy-system-characterization` | `grep-avoid` | all |
| A152 | refactoring-strategist | `agent.md:92` | ALWAYS sequence multi-module refactors via topological sort of the dependency DAG, never by intuition or arbitrary order, and flag any cycle that must be broken first | `grep-avoid` | all |
| A153 | refactoring-strategist | `agent.md:93` | ALWAYS pair "refactor first" (low-`I`, highly-depended-upon modules) with elevated verification rigor — sequencing priority and caution level increase together, they do not trade off | `grep-avoid` | all |
| A154 | refactoring-strategist | `agent.md:96` | ALWAYS prefer incremental over big-bang refactoring unless the quantified expected-remediation-cost argument favors big-bang for the specific batch size under consideration | `grep-require` | all |
| A155 | refactoring-strategist | `agent.md:99` | ALWAYS recompute HotspotScore on a bounded moving window, never treat a hotspot ranking as a permanent, one-time artifact | `grep-avoid` | all |
| A156 | refactoring-strategist | `agent.md:104` | 2. NEVER batch-declare a module set as "low priority" without per-module scoring evidence. | `grep-avoid` | all |
| A157 | refactoring-strategist | `agent.md:177` | Do not approximate or self-derive formulas beyond what this skill already provides (rank-normalized hotspot risk-multiplication scoring, RefactorValue ROI, SQALE-TDR combined-score integration, topological-sort safe-sequencing with Instabil | `grep-avoid` | all |

*Part A total: 157*

---

## Part B — Skill constraints

| ID | Skill | Source | Constraint | Type | Phase |
|---|---|---|---|---|---|
| S001 | system-design | `SKILL.md:935` | Do not skip requirements gathering and jump straight to architecture | `grep-avoid` | P1 |
| S002 | system-design | `SKILL.md:936` | Do not choose technologies without explaining tradeoffs | `grep-avoid` | P1 |
| S003 | system-design | `SKILL.md:937` | Do not ignore non-functional requirements (latency, throughput, availability targets) | `grep-avoid` | P1 |
| S004 | system-design | `SKILL.md:938` | Do not design without considering failure scenarios and recovery | `grep-avoid` | P1 |
| S005 | system-design | `SKILL.md:939` | Do not overlook data consistency requirements across distributed components | `grep-avoid` | P1 |
| S006 | system-design | `SKILL.md:940` | Do not present a single solution without discussing alternatives | `grep-avoid` | P1 |
| S007 | system-design | `SKILL.md:941` | Do not forget about operational concerns (deployment, monitoring, debugging) | `grep-avoid` | P1 |
| S008 | clean-architecture | `SKILL.md:379` | ORM annotations leaking into entities: adding `@Entity`/`@Column` directly to domain classes to avoid writing a separate persistence model — violates the Dependency Rule (section 1) and section 2's explicit "must not import ORM annotations" | `grep-avoid` | P1,P2 |
| S009 | clean-architecture | `SKILL.md:403` | Do not let framework annotations (ORM, HTTP, serialization) bleed into domain entities | `grep-avoid` | P1,P2 |
| S010 | clean-architecture | `SKILL.md:404` | Do not create "service" classes that are just bags of CRUD operations without domain logic | `grep-avoid` | P1,P2 |
| S011 | clean-architecture | `SKILL.md:405` | Do not allow cross-aggregate transactions; use eventual consistency instead | `grep-avoid` | P1,P2 |
| S012 | clean-architecture | `SKILL.md:406` | Do not reference aggregates by object reference; use IDs for cross-aggregate references | `grep-avoid` | P1,P2 |
| S013 | clean-architecture | `SKILL.md:407` | Do not put business logic in controllers or repository implementations | `grep-avoid` | P1,P2 |
| S014 | clean-architecture | `SKILL.md:408` | Do not create one large bounded context for the entire system | `grep-avoid` | P1,P2 |
| S015 | event-driven-architecture | `SKILL.md:400` | Do not use CQRS for: | `grep-avoid` | advisory |
| S016 | event-driven-architecture | `SKILL.md:685` | Do not use synchronous HTTP calls between services in place of events for non-query operations | `grep-avoid` | advisory |
| S017 | event-driven-architecture | `SKILL.md:686` | Do not publish raw database records as events; model events around business intent | `grep-avoid` | advisory |
| S018 | event-driven-architecture | `SKILL.md:687` | Do not ignore idempotency; always design consumers to handle duplicate delivery | `grep-avoid` | advisory |
| S019 | event-driven-architecture | `SKILL.md:688` | Do not design events without metadata (eventId, timestamp, correlationId) | `grep-avoid` | advisory |
| S020 | event-driven-architecture | `SKILL.md:689` | Do not choose choreography for complex multi-step workflows that require compensation; prefer orchestration | `grep-avoid` | advisory |
| S021 | event-driven-architecture | `SKILL.md:690` | Do not skip schema evolution planning; breaking schema changes will crash consumers in production | `grep-avoid` | advisory |
| S022 | event-driven-architecture | `SKILL.md:691` | Do not use a single Kafka partition for a high-throughput topic; plan partition count for the required parallelism | `grep-avoid` | advisory |
| S023 | api-design-core | `SKILL.md:593` | Clients must not retry before the specified time | `grep-avoid` | P1,P4 |
| S024 | api-design-core | `SKILL.md:859` | Do not use verbs in REST URLs (no /getUser, /createOrder) | `grep-avoid` | P1,P4 |
| S025 | api-design-core | `SKILL.md:860` | Do not return 200 status for error responses with error details in the body | `grep-avoid` | P1,P4 |
| S026 | api-design-core | `SKILL.md:861` | Do not expose internal database IDs or implementation details in API responses | `grep-avoid` | P1,P4 |
| S027 | api-design-core | `SKILL.md:862` | Do not return different error formats from different endpoints | `grep-avoid` | P1,P4 |
| S028 | api-design-core | `SKILL.md:863` | Do not break backward compatibility without versioning | `grep-avoid` | P1,P4 |
| S029 | api-design-core | `SKILL.md:864` | Do not skip input validation and sanitization | `grep-avoid` | P1,P4 |
| S030 | api-design-core | `SKILL.md:865` | Do not expose stack traces or internal error messages in production responses | `grep-avoid` | P1,P4 |
| S031 | api-design-core | `SKILL.md:866` | Do not ignore pagination for list endpoints that could return large result sets | `grep-avoid` | P1,P4 |
| S032 | dsa-core | `SKILL.md:537` | 1. Do not recommend complex structures when simple ones suffice (don't use a trie when a hash set works) | `grep-avoid` | P2,P3 |
| S033 | dsa-core | `SKILL.md:538` | 2. Do not ignore space complexity — memory matters in production | `grep-avoid` | P2,P3 |
| S034 | dsa-core | `SKILL.md:539` | 3. Do not present only theoretical knowledge — always tie to practical use cases | `grep-avoid` | P2,P3 |
| S035 | dsa-core | `SKILL.md:540` | 4. Do not skip complexity analysis for any recommendation | `grep-avoid` | P2,P3 |
| S036 | dsa-core | `SKILL.md:541` | 5. Do not assume sorted input unless stated | `grep-avoid` | P2,P3 |
| S037 | dsa-core | `SKILL.md:542` | 6. Do not ignore concurrency implications (thread-safe variants when applicable) | `grep-avoid` | P2,P3 |
| S038 | dsa-core | `SKILL.md:543` | 7. Do not optimize prematurely — profile first, optimize second | `grep-avoid` | P2,P3 |
| S039 | error-handling-patterns | `SKILL.md:333` | Do not use exceptions for normal control flow; reserve them for truly exceptional conditions | `grep-avoid` | P2,P3 |
| S040 | error-handling-patterns | `SKILL.md:395` | Do not include sensitive data: passwords, tokens, PII in exception messages | `grep-avoid` | P2,P3 |
| S041 | error-handling-patterns | `SKILL.md:926` | Do not catch exceptions silently without logging or re-raising | `grep-avoid` | P2,P3 |
| S042 | error-handling-patterns | `SKILL.md:927` | Do not use exceptions for normal control flow (empty collection, optional value) | `grep-avoid` | P2,P3 |
| S043 | error-handling-patterns | `SKILL.md:928` | Do not expose internal exception details (stack traces, SQL errors) in API responses | `grep-avoid` | P2,P3 |
| S044 | error-handling-patterns | `SKILL.md:929` | Do not catch `Exception` or `Throwable` broadly without re-throwing or having a specific reason | `grep-avoid` | P2,P3 |
| S045 | error-handling-patterns | `SKILL.md:930` | Do not build deep exception hierarchies (more than 3-4 levels) | `grep-avoid` | P2,P3 |
| S046 | error-handling-patterns | `SKILL.md:931` | Do not retry non-idempotent operations without implementing idempotency keys | `grep-avoid` | P2,P3 |
| S047 | error-handling-patterns | `SKILL.md:932` | Do not swallow the original cause when translating exceptions; always chain with `from` or `initCause` | `grep-avoid` | P2,P3 |
| S048 | logging-patterns | `SKILL.md:80` | Recommended: NEVER block application for logging (drop with counter) | `grep-avoid` | P2,P3 |
| S049 | logging-patterns | `SKILL.md:218` | [MANDATORY] Access logs: all inbound/outbound connections (with source IP, timestamp) | `grep-require` | P2,P3 |
| S050 | logging-patterns | `SKILL.md:219` | [MANDATORY] Authentication logs: all login attempts (success + failure) | `grep-require` | P2,P3 |
| S051 | logging-patterns | `SKILL.md:220` | [MANDATORY] System event logs: OS-level events (services start/stop, reboots) | `grep-require` | P2,P3 |
| S052 | logging-patterns | `SKILL.md:221` | [MANDATORY] Application logs: all application-level events | `grep-require` | P2,P3 |
| S053 | logging-patterns | `SKILL.md:222` | [MANDATORY] Database query logs: for financial/healthcare applications | `grep-require` | P2,P3 |
| S054 | logging-patterns | `SKILL.md:223` | [MANDATORY] Network flow logs: for cloud deployments (VPC flow logs, firewall logs) | `grep-require` | P2,P3 |
| S055 | logging-patterns | `SKILL.md:414` | Do not log expected not-found results as ERROR: a user fetching a non-existent resource is INFO or WARN | `grep-avoid` | P2,P3 |
| S056 | logging-patterns | `SKILL.md:415` | Do not log validation failures as ERROR: invalid user input is expected; use WARN at most | `grep-avoid` | P2,P3 |
| S057 | logging-patterns | `SKILL.md:416` | Do not log DEBUG in production without dynamic log level control; it will flood aggregation systems | `grep-avoid` | P2,P3 |
| S058 | logging-patterns | `SKILL.md:417` | Do not use WARN for errors that require immediate action; those are ERROR | `grep-avoid` | P2,P3 |
| S059 | logging-patterns | `SKILL.md:418` | Do not set the root logger to DEBUG globally in production; only enable DEBUG for specific packages during investigation | `grep-avoid` | P2,P3 |
| S060 | logging-patterns | `SKILL.md:1066` | Do not log sensitive data: passwords, tokens, PII, payment card data, personal health information | `grep-avoid` | P2,P3 |
| S061 | logging-patterns | `SKILL.md:1067` | Do not use string concatenation or f-strings in log calls; use structured fields | `grep-avoid` | P2,P3 |
| S062 | logging-patterns | `SKILL.md:1068` | Do not set DEBUG level globally in production; it will flood the aggregation pipeline | `grep-avoid` | P2,P3 |
| S063 | logging-patterns | `SKILL.md:1069` | Do not label Prometheus metrics with user IDs, order IDs, or request IDs; high cardinality destroys performance | `grep-avoid` | P2,P3 |
| S064 | logging-patterns | `SKILL.md:1070` | Do not log without a correlation ID in a distributed system; cross-service debugging becomes impossible | `grep-avoid` | P2,P3 |
| S065 | logging-patterns | `SKILL.md:1071` | Do not forget to clear MDC in Java finally blocks; stale MDC context leaks between thread pool requests | `grep-avoid` | P2,P3 |
| S066 | logging-patterns | `SKILL.md:1072` | Do not use print statements for logging in production code; use a proper logging framework | `grep-avoid` | P2,P3 |
| S067 | performance-optimization | `SKILL.md:289` | Do not fetch related data unless explicitly requested (use query parameters to opt in: `?include=orders`) | `grep-avoid` | P2,P3 |
| S068 | performance-optimization | `SKILL.md:313` | `Cache-Control: private`: browser may cache but CDN must not | `grep-avoid` | P2,P3 |
| S069 | performance-optimization | `SKILL.md:504` | Do not suggest micro-optimizations before addressing algorithmic or architectural bottlenecks | `grep-avoid` | P2,P3 |
| S070 | performance-optimization | `SKILL.md:505` | Do not add caching without considering cache invalidation and consistency implications | `grep-avoid` | P2,P3 |
| S071 | performance-optimization | `SKILL.md:506` | Do not tune GC or thread pools without profiling data to justify the change | `grep-avoid` | P2,P3 |
| S072 | performance-optimization | `SKILL.md:507` | Do not over-index databases without understanding write performance impact | `grep-avoid` | P2,P3 |
| S073 | performance-optimization | `SKILL.md:508` | Do not introduce async patterns where synchronous code is simpler and performance is adequate | `grep-avoid` | P2,P3 |
| S074 | performance-optimization | `SKILL.md:509` | Do not optimize code that is not on the critical path | `grep-avoid` | P2,P3 |
| S075 | message-queues-core | `SKILL.md:899` | Do not recommend synchronous communication when asynchronous messaging is appropriate for the use case | `grep-avoid` | advisory |
| S076 | message-queues-core | `SKILL.md:900` | Do not ignore delivery guarantees; always specify at-least-once, at-most-once, or exactly-once semantics | `grep-avoid` | advisory |
| S077 | message-queues-core | `SKILL.md:901` | Do not design messaging without considering consumer idempotency | `grep-avoid` | advisory |
| S078 | message-queues-core | `SKILL.md:902` | Do not skip dead letter queue configuration for production systems | `grep-avoid` | advisory |
| S079 | message-queues-core | `SKILL.md:903` | Do not use a single partition/queue for high-throughput topics that need parallel processing | `grep-avoid` | advisory |
| S080 | message-queues-core | `SKILL.md:904` | Do not ignore schema evolution; always plan for message format changes | `grep-avoid` | advisory |
| S081 | message-queues-core | `SKILL.md:905` | Do not recommend exactly-once delivery without explaining the complexity and performance cost | `grep-avoid` | advisory |
| S082 | message-queues-core | `SKILL.md:906` | Do not forget to monitor consumer lag and queue depth in production | `grep-avoid` | advisory |
| S083 | cloud-security-core | `SKILL.md:821` | Do not recommend disabling CloudTrail, audit logging, or flow logs for cost savings | `grep-avoid` | P3 |
| S084 | cloud-security-core | `SKILL.md:822` | Do not suggest using root account credentials or long-lived access keys for automation | `grep-avoid` | P3 |
| S085 | cloud-security-core | `SKILL.md:823` | Do not recommend overly permissive IAM policies with wildcard actions or resources | `grep-avoid` | P3 |
| S086 | cloud-security-core | `SKILL.md:824` | Do not skip encryption for any data at rest or in transit, even in development environments | `grep-avoid` | P3 |
| S087 | cloud-security-core | `SKILL.md:825` | Do not suggest security group rules with 0.0.0.0/0 for production inbound access | `grep-avoid` | P3 |
| S088 | cloud-security-core | `SKILL.md:826` | Do not recommend storing secrets in environment variables, IaC files, or version control | `grep-avoid` | P3 |
| S089 | cloud-security-core | `SKILL.md:827` | Do not suggest a single cloud provider's tools as the only option without mentioning alternatives | `grep-avoid` | P3 |
| S090 | cloud-security-core | `SKILL.md:828` | Do not ignore compliance requirements when recommending security architecture | `grep-avoid` | P3 |
| S091 | python-core | `SKILL.md:531` | Do not use mutable default arguments: `def f(items=[])` (use `None` and create inside) | `grep-avoid` | P2,P3 |
| S092 | python-core | `SKILL.md:532` | Do not use bare `except:` without specifying exception types | `grep-avoid` | P2,P3 |
| S093 | python-core | `SKILL.md:533` | Do not use `from module import *` in production code | `grep-avoid` | P2,P3 |
| S094 | python-core | `SKILL.md:534` | Do not use global variables for state management | `grep-avoid` | P2,P3 |
| S095 | python-core | `SKILL.md:535` | Do not ignore type hints in new code | `grep-avoid` | P2,P3 |
| S096 | python-core | `SKILL.md:536` | Do not use `os.path` when `pathlib` is available | `grep-avoid` | P2,P3 |
| S097 | python-core | `SKILL.md:537` | Do not use `print()` for logging in libraries (use `logging` module) | `grep-avoid` | P2,P3 |
| S098 | python-core | `SKILL.md:538` | Do not catch and silently swallow exceptions | `grep-avoid` | P2,P3 |
| S099 | python-core | `SKILL.md:539` | Do not use `type()` for type checking; use `isinstance()` | `grep-avoid` | P2,P3 |
| S100 | python-design-patterns-core | `SKILL.md:1666` | Do not port Java patterns mechanically into Python (Strategy does not need an abstract class) | `grep-avoid` | P2,P3 |
| S101 | python-design-patterns-core | `SKILL.md:1667` | Do not use metaclasses when `__init_subclass__` or a class decorator works | `grep-avoid` | P2,P3 |
| S102 | python-design-patterns-core | `SKILL.md:1668` | Do not create abstract base classes for single-implementation hierarchies | `grep-avoid` | P2,P3 |
| S103 | python-design-patterns-core | `SKILL.md:1669` | Do not use Singleton for everything that needs shared state; consider module-level state or DI | `grep-avoid` | P2,P3 |
| S104 | python-design-patterns-core | `SKILL.md:1670` | Do not sacrifice clarity for pattern purity | `grep-avoid` | P2,P3 |
| S105 | python-design-patterns-core | `SKILL.md:1671` | Do not mix multiple patterns in a single class without clear justification | `grep-avoid` | P2,P3 |
| S106 | json-core | `SKILL.md:69` | not: invert a schema (value must not match) | `grep-avoid` | P2,P3 |
| S107 | json-core | `SKILL.md:382` | Do not write JSON with trailing commas or single quotes | `grep-avoid` | P2,P3 |
| S108 | json-core | `SKILL.md:383` | Do not use eval() to parse JSON | `grep-avoid` | P2,P3 |
| S109 | json-core | `SKILL.md:384` | Do not ignore circular references in serialization | `grep-avoid` | P2,P3 |
| S110 | json-core | `SKILL.md:385` | Do not assume JSON preserves property order (objects are unordered) | `grep-avoid` | P2,P3 |
| S111 | json-core | `SKILL.md:386` | Do not use JSON for binary data without encoding (use Base64) | `grep-avoid` | P2,P3 |
| S112 | json-core | `SKILL.md:387` | Do not skip validation of untrusted JSON input | `grep-avoid` | P2,P3 |
| S113 | json-core | `SKILL.md:388` | Do not create deeply nested JSON structures without good reason | `grep-avoid` | P2,P3 |
| S114 | testing-core | `SKILL.md:396` | Do not mock the code under test; mock its dependencies | `grep-avoid` | P5 |
| S115 | testing-core | `SKILL.md:766` | Do not recommend E2E tests for logic that should be unit tested | `grep-avoid` | P5 |
| S116 | testing-core | `SKILL.md:767` | Do not mock the code under test; only mock its dependencies | `grep-avoid` | P5 |
| S117 | testing-core | `SKILL.md:768` | Do not write tests that depend on execution order or shared mutable state | `grep-avoid` | P5 |
| S118 | testing-core | `SKILL.md:769` | Do not ignore flaky tests; fix or quarantine them immediately | `grep-avoid` | P5 |
| S119 | testing-core | `SKILL.md:770` | Do not pursue 100% code coverage at the expense of meaningful, maintainable tests | `grep-avoid` | P5 |
| S120 | testing-core | `SKILL.md:771` | Do not test framework code or trivial getters/setters | `grep-avoid` | P5 |
| S121 | authentication-core | `SKILL.md:228` | Do not require complexity rules (uppercase + number + symbol); they reduce usability without improving security | `grep-avoid` | P3 |
| S122 | authentication-core | `SKILL.md:304` | Do not store sensitive data in JWT payload (it is readable by anyone) | `grep-avoid` | P3 |
| S123 | authentication-core | `SKILL.md:524` | Do not accept session IDs from URL parameters or form fields | `grep-avoid` | P3 |
| S124 | authentication-core | `SKILL.md:567` | Do not include bearer tokens in URLs, logs, or error messages | `grep-avoid` | P3 |
| S125 | authentication-core | `SKILL.md:831` | Do not recommend storing passwords in plaintext or using weak hashing (MD5, SHA-1) | `grep-avoid` | P3 |
| S126 | authentication-core | `SKILL.md:832` | Do not suggest embedding sensitive data in JWT payload without encryption | `grep-avoid` | P3 |
| S127 | authentication-core | `SKILL.md:833` | Do not recommend the OAuth 2.0 implicit flow; use authorization code with PKCE instead | `grep-avoid` | P3 |
| S128 | authentication-core | `SKILL.md:834` | Do not skip input validation on authentication endpoints | `grep-avoid` | P3 |
| S129 | authentication-core | `SKILL.md:835` | Do not suggest disabling HTTPS for any authentication flow, even in development | `grep-avoid` | P3 |
| S130 | authentication-core | `SKILL.md:836` | Do not hardcode secrets, API keys, or credentials in source code | `grep-avoid` | P3 |
| S131 | authentication-core | `SKILL.md:837` | Do not recommend custom cryptographic implementations over established libraries | `grep-avoid` | P3 |
| S132 | authentication-core | `SKILL.md:838` | Do not ignore session fixation, CSRF, or XSS vulnerabilities in authentication flows | `grep-avoid` | P3 |
| S133 | application-security-core | `SKILL.md:601` | Do not copy secrets, credentials, or SSH keys into image layers (even if deleted later, they persist) | `grep-avoid` | P3 |
| S134 | application-security-core | `SKILL.md:864` | Do not recommend disabling security controls for convenience (CSRF protection, input validation) | `grep-avoid` | P3 |
| S135 | application-security-core | `SKILL.md:865` | Do not suggest client-side-only validation as a security measure | `grep-avoid` | P3 |
| S136 | application-security-core | `SKILL.md:866` | Do not recommend security through obscurity as a primary defense | `grep-avoid` | P3 |
| S137 | application-security-core | `SKILL.md:867` | Do not ignore transitive dependencies when evaluating software composition security | `grep-avoid` | P3 |
| S138 | application-security-core | `SKILL.md:868` | Do not suggest deploying containers as root or with unnecessary Linux capabilities | `grep-avoid` | P3 |
| S139 | application-security-core | `SKILL.md:869` | Do not recommend storing secrets in source code, environment variables without encryption, or container images | `grep-avoid` | P3 |
| S140 | application-security-core | `SKILL.md:870` | Do not dismiss SAST findings without investigation; false positives should be documented and suppressed | `grep-avoid` | P3 |
| S141 | application-security-core | `SKILL.md:871` | Do not suggest WAF as a replacement for secure coding; it is a supplementary layer only | `grep-avoid` | P3 |
| S142 | unit-testing-core | `SKILL.md:153` | Any function that computes a deterministic value from a domain formula (mathematical, financial, date/time, geometric, cryptographic-encoding, statistical, or similar) MUST have at least one test asserting against a value obtained from a so | `exec` | P5 |
| S143 | unit-testing-core | `SKILL.md:363` | Unit test fixtures must not contain personal data of Indian residents. Real production data — names, Aadhaar numbers, PAN, mobile numbers, email addresses — is prohibited in unit test setup methods. Use synthetic data generators (Faker.js,  | `grep-avoid` | P5 |
| S144 | unit-testing-core | `SKILL.md:389` | Do not equate 100% statement coverage with "fully tested" — SC is the weakest criterion and misses all uncovered branches. | `grep-avoid` | P5 |
| S145 | unit-testing-core | `SKILL.md:390` | Do not use Mocks for every collaborator — overuse of mock-based verification creates fragile tests that break on safe refactorings. | `grep-avoid` | P5 |
| S146 | unit-testing-core | `SKILL.md:391` | Do not share mutable global state between tests — violates Independence and causes masked defects. | `grep-avoid` | P5 |
| S147 | unit-testing-core | `SKILL.md:392` | Do not add `Thread.sleep` to handle async side effects — creates flaky, environment-dependent tests. | `grep-avoid` | P5 |
| S148 | unit-testing-core | `SKILL.md:393` | Do not use real production PII in test fixtures — violates DPDP Act 2023 §8(4). | `grep-avoid` | P5 |
| S149 | unit-testing-core | `SKILL.md:394` | Do not skip MC/DC for safety-critical code paths — DO-178C DAL-A compliance requires it regardless of project schedule. | `grep-avoid` | P5 |
| S150 | unit-testing-core | `SKILL.md:395` | Do not report only mutation score without structural coverage — mutation score over trivial code inflates the metric. | `grep-avoid` | P5 |
| S151 | unit-testing-core | `SKILL.md:396` | Do not treat `isinstance()`, range checks, or non-null assertions as sufficient verification for a computed-value function — they cannot distinguish a correct implementation from a consistently wrong one (§6, M4 corollary). | `grep-avoid` | P5 |
| S152 | mutation-testing-core | `SKILL.md:425` | 1. ALWAYS exclude equivalent mutants from the MS denominator — `MS = killed / (total - equivalent)`, never `killed / total`. | `grep-avoid` | P5 |
| S153 | mutation-testing-core | `SKILL.md:426` | 2. ALWAYS run mutation testing incrementally in CI using diff-based mode (PItest `historyInputLocation`, Stryker `incremental: true`) — full-codebase mutation on every PR is cost-prohibitive. | `exec` | P5 |
| S154 | mutation-testing-core | `SKILL.md:427` | 3. NEVER target MS = 100% as a CI gate — equivalent mutants make this impossible and the effort is sublinear above ~90%. | `grep-avoid` | P5 |
| S155 | mutation-testing-core | `SKILL.md:430` | 6. NEVER run mutation testing without first achieving at least 60% branch coverage — mutation testing below that baseline produces mostly noise (many survived mutants due to uncovered paths, not weak assertions). | `grep-avoid` | P5 |
| S156 | mutation-testing-core | `SKILL.md:432` | 8. NEVER include test-helper utilities, generated code, or data transfer objects in mutation target scope — only business logic and algorithms. | `grep-avoid` | P5 |
| S157 | mutation-testing-core | `SKILL.md:438` | Do not use mutation score as the sole quality metric — it complements, not replaces, specification-based testing. | `grep-avoid` | P5 |
| S158 | mutation-testing-core | `SKILL.md:439` | Do not apply mutation testing to all code uniformly — prioritize mutation testing for core business logic, mathematical computations, and safety-critical paths. | `grep-avoid` | P5 |
| S159 | mutation-testing-core | `SKILL.md:440` | Do not attempt to manually kill every survived mutant without first checking whether it is equivalent — wasted effort is the primary mutation testing productivity killer. | `grep-avoid` | P5 |
| S160 | mutation-testing-core | `SKILL.md:441` | Do not expose mutation HTML reports publicly or commit them to version control — they reveal the exact behavioral gaps in the test suite, which is a security-relevant disclosure for financial and security-sensitive code. | `grep-avoid` | P5 |
| S161 | mutation-testing-core | `SKILL.md:442` | Do not use mutation testing as a replacement for code review — it finds missing tests, not design flaws or architecture issues. | `grep-avoid` | P5 |
| S162 | mutation-testing-core | `SKILL.md:443` | Do not ignore timeout mutants — they indicate infinite loop possibilities triggered by mutations, which can mask real fault conditions. | `grep-avoid` | P5 |
| S163 | shift-left-testing-core | `SKILL.md:622` | Do not treat BDD as a test automation tool alone — it is a collaboration and specification method. | `grep-avoid` | P5 |
| S164 | shift-left-testing-core | `SKILL.md:623` | Do not write Gherkin scenarios that test implementation details (database queries, HTTP calls) — test observable behaviour. | `grep-avoid` | P5 |
| S165 | shift-left-testing-core | `SKILL.md:624` | Do not skip the "Given" context — every scenario needs explicit preconditions. | `grep-avoid` | P5 |
| S166 | shift-left-testing-core | `SKILL.md:625` | Do not create overlapping Gherkin steps that do different things in different contexts. | `grep-avoid` | P5 |
| S167 | shift-left-testing-core | `SKILL.md:626` | Do not implement BDD without Three Amigos sessions — the value is in the conversation, not just the syntax. | `grep-avoid` | P5 |
| S168 | shift-left-testing-core | `SKILL.md:627` | Do not use "And" as the first step in a scenario — Gherkin steps must begin with Given/When/Then. | `grep-avoid` | P5 |
| S169 | shift-left-testing-core | `SKILL.md:628` | Do not treat the 70:20:10 ratio as fixed — adjust based on your specific risk profile and C_i values. | `grep-avoid` | P5 |
| S170 | property-based-testing-core | `SKILL.md:572` | Hypothesis and fast-check strategies must not produce actual personal data. For India-specific test data: | `grep-avoid` | P5 |
| S171 | property-based-testing-core | `SKILL.md:608` | 1. ALWAYS define custom Arbitrary/Gen instances or composite strategies for domain types — pure primitive generators miss domain constraints and produce mostly invalid/discarded inputs. | `grep-require` | P5 |
| S172 | property-based-testing-core | `SKILL.md:609` | 2. ALWAYS let the framework shrink before reporting a failure — raw failing input is rarely the minimal case; report the shrunk counterexample. | `exec` | P5 |
| S173 | property-based-testing-core | `SKILL.md:610` | 3. NEVER use `random.seed()` or equivalent to pin seeds manually — use the framework's database mechanism (`@settings(database=...)` in Hypothesis) for reproducible failures without seed pinning. | `grep-avoid` | P5 |
| S174 | property-based-testing-core | `SKILL.md:614` | 7. NEVER write properties that trivially pass for all inputs (e.g., `assert len(xs) >= 0` — always true). Properties must be falsifiable in principle; only good properties can catch real bugs. | `grep-avoid` | P5 |
| S175 | property-based-testing-core | `SKILL.md:621` | Do not use PBT as a replacement for carefully chosen example tests — edge cases known from domain knowledge (e.g., Aadhaar exactly 12 digits, GST rate exactly 0%) should remain as explicit example tests. | `grep-avoid` | P5 |
| S176 | property-based-testing-core | `SKILL.md:622` | Do not write properties that simply test language primitives (e.g., asserting that Python's built-in `sorted()` is sorted) — test your own code, not the language or framework. | `grep-avoid` | P5 |
| S177 | property-based-testing-core | `SKILL.md:623` | Do not use `@settings(max_examples=10)` in production CI — this reduces the space explored and defeats the purpose of PBT. The default 100 is a minimum; increase to 500–1000 for financial calculation properties. | `grep-avoid` | P5 |
| S178 | property-based-testing-core | `SKILL.md:624` | Do not ignore `HealthCheck.too_slow` warnings by suppressing them — they indicate the strategy is inefficient (high discard rate or slow generation); fix the strategy instead. | `grep-avoid` | P5 |
| S179 | property-based-testing-core | `SKILL.md:625` | Do not write stateful machine tests without `@invariant()` decorators — a machine without invariants only tests that no exception is raised, not behavioral correctness. | `grep-avoid` | P5 |
| S180 | property-based-testing-core | `SKILL.md:626` | Do not rely on PBT to test concurrent behavior — it generates sequential inputs; use dedicated concurrency testing tools (e.g., Jepsen, linearizability checkers) for concurrent correctness. | `grep-avoid` | P5 |
| S181 | cyber-risk-quantification-core | `SKILL.md:1539` | 1. **Do NOT use heat maps as final risk output** -- heat maps are screening tools, not decision-support metrics | `grep-avoid` | advisory |
| S182 | cyber-risk-quantification-core | `SKILL.md:1540` | 2. **Do NOT give single-point ALE without distribution** -- always provide range or percentiles | `grep-avoid` | advisory |
| S183 | cyber-risk-quantification-core | `SKILL.md:1541` | 3. **Do NOT assume independence** between cyber risk scenarios without justification | `grep-avoid` | advisory |
| S184 | cyber-risk-quantification-core | `SKILL.md:1542` | 4. **Do NOT use Gaussian copula for catastrophic risk** -- Student-t or other heavy-tailed copulas required | `grep-avoid` | advisory |
| S185 | cyber-risk-quantification-core | `SKILL.md:1543` | 5. **Do NOT ignore secondary losses (PLM2)** -- regulatory fines, litigation, reputation damage often exceed primary losses | `grep-avoid` | advisory |
| S186 | cyber-risk-quantification-core | `SKILL.md:1544` | 6. **Do NOT extrapolate VaR to tail** -- VaR says nothing about losses beyond the threshold; use CVaR | `grep-avoid` | advisory |
| S187 | cyber-risk-quantification-core | `SKILL.md:1545` | 7. **Do NOT skip convergence checks** -- verify MC simulation has converged before reporting results | `grep-avoid` | advisory |
| S188 | cyber-risk-quantification-core | `SKILL.md:1546` | 8. **Do NOT use outdated breach cost data** -- use most recent IBM CODB or equivalent | `grep-avoid` | advisory |
| S189 | cyber-risk-quantification-core | `SKILL.md:1547` | 9. **Do NOT ignore DPDP Act penalties** for Indian organizations -- Rs 250 Cr max is material | `grep-avoid` | advisory |
| S190 | cyber-risk-quantification-core | `SKILL.md:1548` | 10. **Do NOT conflate AEP and OEP** -- they answer different questions (aggregate vs single event) | `grep-avoid` | advisory |
| S191 | cyber-risk-quantification-core | `SKILL.md:1549` | 11. **Do NOT apply Gordon-Loeb blindly** -- the 1/e bound assumes specific functional forms; real control effectiveness may differ | `grep-avoid` | advisory |
| S192 | cyber-risk-quantification-core | `SKILL.md:1550` | 12. **Do NOT price cyber insurance without tail modeling** -- pure premium (AAL) is insufficient; must include risk load based on CVaR | `grep-avoid` | advisory |
| S193 | security-governance-compliance | `SKILL.md:937` | Do not recommend ignoring or bypassing regulatory requirements regardless of cost or complexity concerns | `grep-avoid` | advisory |
| S194 | security-governance-compliance | `SKILL.md:938` | Do not suggest that compliance alone equals security; compliance is a minimum baseline, not a security guarantee | `grep-avoid` | advisory |
| S195 | security-governance-compliance | `SKILL.md:939` | Do not recommend purchasing GRC tools as a substitute for establishing governance processes and culture | `grep-avoid` | advisory |
| S196 | security-governance-compliance | `SKILL.md:940` | Do not overlook jurisdiction-specific requirements (India DPDP Act, GDPR, state privacy laws) when advising on compliance | `grep-avoid` | advisory |
| S197 | security-governance-compliance | `SKILL.md:941` | Do not recommend one-size-fits-all compliance approaches; tailor to organization's risk profile and regulatory obligations | `grep-avoid` | advisory |
| S198 | security-governance-compliance | `SKILL.md:942` | Do not skip risk assessment when implementing controls; controls must be justified by identified risks | `grep-avoid` | advisory |
| S199 | security-governance-compliance | `SKILL.md:943` | Do not treat compliance as a point-in-time activity; continuous compliance monitoring is essential | `grep-avoid` | advisory |
| S200 | security-governance-compliance | `SKILL.md:944` | Do not ignore third-party and supply chain risk in governance programs | `grep-avoid` | advisory |
| S201 | vulnerability-management-core | `SKILL.md:562` | OT/ICS/SCADA: NEVER active scan without OT team approval | `grep-avoid` | advisory |
| S202 | vulnerability-management-core | `SKILL.md:1465` | This means most CVEs (95-98%) will NEVER be exploited | `grep-avoid` | advisory |
| S203 | vulnerability-management-core | `SKILL.md:1832` | 1. Do NOT use CVSS score alone for patch prioritization — always combine with EPSS and threat intelligence | `grep-avoid` | advisory |
| S204 | vulnerability-management-core | `SKILL.md:1833` | 2. Do NOT apply CVSS v3.1 formula to CVSS v4.0 vectors — they use fundamentally different scoring methods | `grep-avoid` | advisory |
| S205 | vulnerability-management-core | `SKILL.md:1834` | 3. Do NOT ignore low-CVSS vulnerabilities with high EPSS — they represent real exploitation risk | `grep-avoid` | advisory |
| S206 | vulnerability-management-core | `SKILL.md:1835` | 4. Do NOT treat EPSS as a static score — it updates daily and must be refreshed | `grep-avoid` | advisory |
| S207 | vulnerability-management-core | `SKILL.md:1836` | 5. Do NOT recommend unauthenticated scans as sufficient for compliance — SEBI/RBI require authenticated VAPT | `grep-avoid` | advisory |
| S208 | vulnerability-management-core | `SKILL.md:1837` | 6. Do NOT suggest patching production systems without testing phase — always include lab validation | `grep-avoid` | advisory |
| S209 | vulnerability-management-core | `SKILL.md:1838` | 7. Do NOT dismiss CISA KEV entries based on CVSS score — KEV = confirmed exploitation regardless of severity | `grep-avoid` | advisory |
| S210 | vulnerability-management-core | `SKILL.md:1839` | 8. Do NOT recommend active scanning of OT/ICS/SCADA without OT team coordination | `grep-avoid` | advisory |
| S211 | vulnerability-management-core | `SKILL.md:1840` | 9. Do NOT omit rollback procedures when recommending patch deployment | `grep-avoid` | advisory |
| S212 | vulnerability-management-core | `SKILL.md:1841` | 10. Do NOT provide vulnerability management advice without considering India regulatory requirements for regulated entities | `grep-avoid` | advisory |
| S213 | india-cyber-regulatory-core | `SKILL.md:323` | Aggregate Cap**: The total penalties imposed on a single Data Fiduciary shall not exceed Rs.500 Crore in aggregate across all breaches determined in a single proceeding or related proceedings. | `grep-avoid` | advisory |
| S214 | india-cyber-regulatory-core | `SKILL.md:353` | 44(3): Repeal shall not affect any right, privilege, obligation already accrued. | `grep-avoid` | advisory |
| S215 | india-cyber-regulatory-core | `SKILL.md:887` | 28(2): Identity information stored in CIDR shall not be published, displayed, or posted publicly. | `grep-avoid` | advisory |
| S216 | india-cyber-regulatory-core | `SKILL.md:888` | 28(3): Biometric information collected for Aadhaar shall not be shared with anyone for any reason. | `grep-avoid` | advisory |
| S217 | india-cyber-regulatory-core | `SKILL.md:889` | 28(5): Core biometric information (fingerprint, iris, other biological attribute) shall not be shared under any circumstances. | `grep-avoid` | advisory |
| S218 | india-cyber-regulatory-core | `SKILL.md:1333` | 1. Do NOT cite Section 66A as valid law (struck down in 2015). | `grep-avoid` | advisory |
| S219 | india-cyber-regulatory-core | `SKILL.md:1334` | 2. Do NOT confuse DPDP Act penalties with IT Act penalties (different statutes, different amounts). | `grep-avoid` | advisory |
| S220 | india-cyber-regulatory-core | `SKILL.md:1335` | 3. Do NOT state DPDP Act is "fully in force" -- phased implementation per Rules 2025. | `grep-avoid` | advisory |
| S221 | india-cyber-regulatory-core | `SKILL.md:1336` | 4. Do NOT cite Section 65B of Indian Evidence Act for post-April 2024 cases -- use Section 63 of BSA 2023. | `grep-avoid` | advisory |
| S222 | india-cyber-regulatory-core | `SKILL.md:1337` | 5. Do NOT assume all organisations face same SEBI CSCRF requirements -- graded by entity category. | `grep-avoid` | advisory |
| S223 | india-cyber-regulatory-core | `SKILL.md:1338` | 6. Do NOT conflate CERT-In 6-hour reporting with DPDP 72-hour breach notification -- both apply independently. | `grep-avoid` | advisory |
| S224 | india-cyber-regulatory-core | `SKILL.md:1339` | 7. Do NOT state Aadhaar can be used freely by private sector (restricted post-Puttaswamy judgment). | `grep-avoid` | advisory |
| S225 | india-cyber-regulatory-core | `SKILL.md:1340` | 8. Do NOT ignore sector-specific data localization when discussing cross-border transfer under DPDP Act. | `grep-avoid` | advisory |
| S226 | india-cyber-regulatory-core | `SKILL.md:1341` | 9. Do NOT present SPDI Rules 2011 and DPDP Rules 2025 as mutually exclusive -- transitional overlap exists. | `grep-avoid` | advisory |
| S227 | india-cyber-regulatory-core | `SKILL.md:1342` | 10. Do NOT calculate penalties without noting the Rs.500 Cr aggregate cap per proceeding. | `grep-avoid` | advisory |
| S228 | threat-modeling-core | `SKILL.md:443` | 1. **Do not treat DREAD as cardinal** — never multiply, average into ROI, or quote a DREAD score as an absolute severity. It ranks; it does not measure (M2). | `grep-avoid` | advisory |
| S229 | threat-modeling-core | `SKILL.md:444` | 2. **Do not re-derive CVSS v4.0 / EPSS / SSVC** — they are owned by `vulnerability-management-core`; this skill only references and composes them (M6). | `grep-avoid` | advisory |
| S230 | threat-modeling-core | `SKILL.md:445` | 3. **Do not assume independence under common-cause** — shared credentials/platforms/trust roots break the M1/M3 product forms; use M5. | `grep-avoid` | advisory |
| S231 | threat-modeling-core | `SKILL.md:446` | 4. **Do not skip trust-boundary enumeration** — a threat model without boundaries misses the majority of STRIDE findings. | `grep-avoid` | advisory |
| S232 | threat-modeling-core | `SKILL.md:447` | 5. **Do not collapse the Manadhata-Wing RAM triple to a scalar without disclosing the weights** — the partial order is the honest comparison; the scalar is a policy choice (M4). | `grep-avoid` | advisory |
| S233 | threat-modeling-core | `SKILL.md:448` | 6. **Do not run the tools or produce the audit artifacts here** — this is a knowledge skill; execution belongs to the Phase F agents (`threat-modeling-specialist`, `security-lead-auditor`, etc.). | `grep-avoid` | advisory |
| S234 | context-window-optimization-core | `SKILL.md:541` | Do not assume token count equals word count; always use a tokenizer (tiktoken, sentencepiece) for precise measurement -- the ratio is approximately 0.75 words per token for English prose but varies significantly with code, JSON, and non-Eng | `grep-avoid` | all |
| S235 | context-window-optimization-core | `SKILL.md:542` | Do not apply maximum compression ratios greater than 20x LLMLingua without first measuring task accuracy on a held-out evaluation set -- accuracy loss becomes significant above 10x | `grep-avoid` | all |
| S236 | context-window-optimization-core | `SKILL.md:543` | Do not evict the system prompt or current user message from the context window under any circumstances -- these are protected anchors that define the task | `grep-avoid` | all |
| S237 | context-window-optimization-core | `SKILL.md:544` | Do not mix context chunks collected under different DPDP Act purposes into a single context bundle -- this is a Section 4 violation | `grep-avoid` | all |
| S238 | context-window-optimization-core | `SKILL.md:545` | Do not omit audit log entries for context bundles containing personal data of Indian users -- CERT-In Direction 6(1)(b) mandates 180-day retention | `grep-avoid` | all |
| S239 | context-window-optimization-core | `SKILL.md:546` | Do not use the MHA KV cache formula when the model uses GQA or MQA -- the n_kv_heads term differs and the formula will overestimate memory by the head ratio factor | `grep-avoid` | all |
| S240 | context-window-optimization-core | `SKILL.md:547` | Do not apply sliding window attention complexity analysis (M3) to models that use full attention -- verify the model architecture before claiming O(n) scaling | `grep-avoid` | all |
| S241 | differential-context-routing-core | `SKILL.md:132` | Financial context (client portfolios, trade data, position information) must not route to agents without explicit need-to-know clearance, even if relevance score is high. | `grep-avoid` | all |
| S242 | differential-context-routing-core | `SKILL.md:138` | Applied rule: context chunks containing CII-adjacent data must be isolated to a separate routing namespace. Agents processing CII context must not receive non-CII agent outputs in the same context window. | `grep-avoid` | all |
| S243 | differential-context-routing-core | `SKILL.md:429` | Do not send the full GSD to any agent except the orchestrator on its first invocation. The entire value of differential routing collapses when any agent receives the full document. | `grep-avoid` | all |
| S244 | differential-context-routing-core | `SKILL.md:430` | Do not use a fixed one-size-fits-all relevance threshold for all agent types. QA agents need precision (high theta); research agents need recall (low theta). | `grep-avoid` | all |
| S245 | differential-context-routing-core | `SKILL.md:431` | Do not skip the empty-delta check. Sending an empty context bundle wastes one LLM call and can confuse agent state tracking. | `grep-avoid` | all |
| S246 | differential-context-routing-core | `SKILL.md:432` | Do not ignore POMDP belief state after observing low-quality output. Low quality is the signal that the agent had insufficient context; the correct response is to lower theta and resend enriched context. | `grep-avoid` | all |
| S247 | differential-context-routing-core | `SKILL.md:433` | Do not route financial data (SEBI CSCRF) or CII data (NCIIPC) without checking the access clearance matrix, even if the relevance score is above threshold. | `grep-avoid` | all |
| S248 | differential-context-routing-core | `SKILL.md:434` | Do not neglect the recency boost in hybrid relevance scoring. Context from the current phase is significantly more actionable than context from two phases ago and should receive higher weight. | `grep-avoid` | all |
| S249 | differential-context-routing-core | `SKILL.md:435` | Do not apply the greedy algorithm without verifying that the coverage function satisfies monotonicity and submodularity. A non-submodular F does not guarantee the (1-1/e) bound. | `grep-avoid` | all |
| S250 | multi-agent-context-isolation-core | `SKILL.md:409` | Do not implement namespace isolation using only application-level checks without API-level scoping -- an application-level check can be bypassed by a misconfigured tool or direct Redis access; the namespace key pattern must be enforced at t | `grep-avoid` | all |
| S251 | multi-agent-context-isolation-core | `SKILL.md:410` | Do not carry context from previous orchestration sessions into new agent namespaces; this is Type 3 leakage and violates DPDP Act 2023 purpose limitation (Section 4). | `grep-avoid` | all |
| S252 | multi-agent-context-isolation-core | `SKILL.md:411` | Do not skip PII detection before injecting chunks that contain any user-submitted text; free-form text is the most common vector for accidental personal data introduction into agent contexts. | `grep-avoid` | all |
| S253 | multi-agent-context-isolation-core | `SKILL.md:412` | Do not use MD5 or SHA-1 for Merkle-DAG hashes; both are cryptographically broken and do not satisfy the collision-resistance property required by M5. SHA-256 is the minimum per CERT-In and NIST guidelines. | `grep-avoid` | all |
| S254 | multi-agent-context-isolation-core | `SKILL.md:413` | Do not combine personal data chunks with different DPDP Act 2023 consent purposes in one namespace; a namespace that mixes consent purposes makes per-purpose access control impossible. | `grep-avoid` | all |
| S255 | multi-agent-context-isolation-core | `SKILL.md:414` | Do not treat Type 2 indirect leakage (output similarity) as acceptable collateral; scan agent outputs for cosine similarity > 0.85 against other namespaces' content and alert when triggered. | `grep-avoid` | all |
| S256 | multi-agent-context-isolation-core | `SKILL.md:415` | Do not apply BLP controls without tranquility (the assumption that clearance levels do not change during an active session); allowing clearance escalation mid-session invalidates the M1 proof and creates covert channels. | `grep-avoid` | all |
| S257 | multi-agent-context-isolation-core | `SKILL.md:416` | Do not route financial data chunks based on relevance score alone in SEBI-regulated deployments; access clearance must be checked independently of relevance per SEBI CSCRF 2024. | `grep-avoid` | all |
| S258 | rag-faithfulness-core | `SKILL.md:337` | RAG systems that retrieve and synthesize personal data (medical records, financial history, KYC information, user profiles) must not introduce fabricated personal data claims beyond what was retrieved. | `grep-avoid` | P4 |
| S259 | rag-faithfulness-core | `SKILL.md:644` | Do not use ROUGE or BLEU to measure RAG faithfulness. ROUGE/BLEU measure lexical overlap between generated and reference text, not semantic grounding in retrieved context. A model can achieve high ROUGE by copying retrieved text verbatim wh | `grep-avoid` | P4 |
| S260 | rag-faithfulness-core | `SKILL.md:646` | Do not conflate RAGAS Faithfulness (grounded in retrieved context C) with factual accuracy (true per world knowledge K). A faithful answer to a RAG system with incorrect documents is faithful but factually wrong. Faithfulness is a necessary | `grep-avoid` | P4 |
| S261 | rag-faithfulness-core | `SKILL.md:648` | Do not skip atomic decomposition when measuring faithfulness. Evaluating faithfulness at the sentence level misses partial hallucinations where a single sentence contains both grounded and ungrounded claims. A sentence "The system processes | `grep-avoid` | P4 |
| S262 | rag-faithfulness-core | `SKILL.md:650` | Do not apply a single faithfulness threshold across all deployment contexts. F > 0.85 may be appropriate for a general-purpose QA system, but F > 0.95 is the minimum for systems processing personal financial data under RBI Digital Lending G | `grep-avoid` | P4 |
| S263 | rag-faithfulness-core | `SKILL.md:652` | Do not measure faithfulness only on happy-path queries. Evaluate on adversarial inputs (out-of-scope questions, questions whose answers are NOT in the knowledge base) to verify the system appropriately refuses or caveats rather than halluci | `grep-avoid` | P4 |
| S264 | rag-faithfulness-core | `SKILL.md:654` | Do not use the same LLM for generation and faithfulness evaluation (the judge and the judged). Self-evaluation introduces systematic bias — the model tends to rate its own outputs as faithful. Use a separate judge model (different provider  | `grep-avoid` | P4 |
| S265 | context-faithfulness-core | `SKILL.md:519` | **Do not use ROUGE as a faithfulness metric.** ROUGE measures lexical overlap (n-gram recall/precision). A summary can paraphrase the source perfectly (high faithfulness, low ROUGE) or copy irrelevant n-grams (low faithfulness, high ROUGE). | `grep-avoid` | P4 |
| S266 | context-faithfulness-core | `SKILL.md:521` | **Do not confuse context faithfulness (→ source document D) with RAG faithfulness (→ retrieved chunks C).** A RAG-faithful response that cites its retrieved chunks may still be context-unfaithful if the chunks themselves diverge from the fu | `grep-avoid` | P4 |
| S267 | context-faithfulness-core | `SKILL.md:523` | **Do not use BERTScore alone for binary consistency detection.** BERTScore is a graded semantic overlap metric. Its AUC on SummaC benchmark is substantially lower than SummaC. Use it as a continuous signal, not a classifier. | `grep-avoid` | P4 |
| S268 | context-faithfulness-core | `SKILL.md:525` | **Do not apply FEQA and QAEval interchangeably.** FEQA measures whether summary claims are supported (faithfulness precision). QAEval measures whether reference content is covered (coverage recall). Using QAEval when you need faithfulness w | `grep-avoid` | P4 |
| S269 | context-faithfulness-core | `SKILL.md:527` | **Do not skip the SummaC_ZS^min score** when any downstream use case involves trust or compliance. The mean score can be high even when one summary sentence is entirely fabricated, if all other sentences are well-supported. | `grep-avoid` | P4 |
| S270 | context-faithfulness-core | `SKILL.md:529` | **Do not aggregate faithfulness scores with arithmetic mean** when any single catastrophic failure must be detected. Use harmonic mean (dominated by minimum) or apply the compound flag rule (logical OR of threshold violations). | `grep-avoid` | P4 |
| S271 | self-consistency-core | `SKILL.md:361` | Do not apply self-consistency to open-ended creative generation where output diversity is desired rather than penalized | `grep-avoid` | P4 |
| S272 | self-consistency-core | `SKILL.md:362` | Do not set θ_FLARE > 0.8 — this triggers retrieval on nearly every token, overwhelming the retrieval system with unnecessary calls | `grep-avoid` | P4 |
| S273 | self-consistency-core | `SKILL.md:363` | Do not conflate CS with factual correctness — CS measures inter-sample agreement, not ground-truth accuracy | `grep-avoid` | P4 |
| S274 | self-consistency-core | `SKILL.md:364` | Do not deploy with k=1 (greedy) for safety-critical domains — single-sample outputs are inadmissible under MeitY Safety principle | `grep-avoid` | P4 |
| S275 | prompt-engineering-core | `SKILL.md:683` | Do not recommend overly complex prompt patterns when simple instructions suffice | `grep-avoid` | P0 |
| S276 | prompt-engineering-core | `SKILL.md:684` | Do not ignore the specific model's strengths and limitations when designing prompts | `grep-avoid` | P0 |
| S277 | prompt-engineering-core | `SKILL.md:685` | Do not create prompts that are brittle and break with slight input variations | `grep-avoid` | P0 |
| S278 | prompt-engineering-core | `SKILL.md:686` | Do not skip testing and evaluation; untested prompts are unreliable prompts | `grep-avoid` | P0 |
| S279 | prompt-engineering-core | `SKILL.md:687` | Do not include sensitive data or secrets in prompt templates | `grep-avoid` | P0 |
| S280 | prompt-engineering-core | `SKILL.md:688` | Do not assume one prompt works for all models; each model has different behavior | `grep-avoid` | P0 |
| S281 | prompt-generation-core | `SKILL.md:659` | Do not run optimization without a clear, measurable metric — optimization without objective is random search | `grep-avoid` | P0 |
| S282 | prompt-generation-core | `SKILL.md:660` | Do not use the same dataset for optimization and final evaluation — always hold out a test set | `grep-avoid` | P0 |
| S283 | prompt-generation-core | `SKILL.md:661` | Do not skip baseline measurement — cannot know if generation improved things without before/after | `grep-avoid` | P0 |
| S284 | prompt-generation-core | `SKILL.md:662` | Do not apply compression aggressively beyond 20x without measuring quality drop | `grep-avoid` | P0 |
| S285 | prompt-generation-core | `SKILL.md:663` | Do not ignore diversity in beam/population — semantically identical candidates waste compute | `grep-avoid` | P0 |
| S286 | prompt-generation-core | `SKILL.md:664` | Do not apply OPRO with a tiny trajectory (<5 data points) — LLM needs history to improve | `grep-avoid` | P0 |
| S287 | hallucination-detection-core | `SKILL.md:700` | Do not claim an output is "hallucination-free" based on a single detection method — each method has blind spots; use ensemble detection for production systems. | `grep-avoid` | P5,P6 |
| S288 | hallucination-detection-core | `SKILL.md:701` | Do not apply ROUGE or BLEU for hallucination detection — they measure surface overlap, not semantic faithfulness; a response can score 0 ROUGE and be perfectly faithful, or score 0.9 ROUGE and be completely wrong through word reordering. | `grep-avoid` | P5,P6 |
| S289 | hallucination-detection-core | `SKILL.md:702` | Do not use semantic entropy alone without also checking against the context — SE measures internal consistency across samples, not faithfulness to a specific source document. | `grep-avoid` | P5,P6 |
| S290 | hallucination-detection-core | `SKILL.md:703` | Do not treat SelfCheckGPT NLI score of 0.3 as "low risk" without domain context — in medical, legal, and safety-critical domains, flag at 0.1 and block at 0.2. | `grep-avoid` | P5,P6 |
| S291 | hallucination-detection-core | `SKILL.md:704` | Do not apply FactScore to open-ended creative generation where factuality is not the criterion — FactScore requires a ground-truth knowledge base; applying it to fiction or opinion generation is category error. | `grep-avoid` | P5,P6 |
| S292 | hallucination-detection-core | `SKILL.md:705` | Do not use uncalibrated NLI model scores as probabilities — always apply temperature scaling or Platt scaling calibration before threshold-based decisions. | `grep-avoid` | P5,P6 |
| S293 | hallucination-detection-core | `SKILL.md:706` | Do not skip the bidirectionality check in semantic equivalence clustering — unidirectional entailment (r_i entails r_j but not r_j entails r_i) captures implication, not equivalence, and will merge unrelated responses into the same cluster. | `grep-avoid` | P5,P6 |
| S294 | uncertainty-quantification-core | `SKILL.md:342` | Do not report ECE alone without MCE — low ECE can coexist with catastrophic MCE in a single poorly-calibrated confidence bin | `grep-avoid` | P5,P6 |
| S295 | uncertainty-quantification-core | `SKILL.md:343` | Do not optimize T* on the same data used for evaluation — temperature scaling requires a separate held-out validation set; using test data constitutes leakage | `grep-avoid` | P5,P6 |
| S296 | uncertainty-quantification-core | `SKILL.md:344` | Do not interpret conformal prediction sets as Bayesian credal intervals — they provide frequentist marginal coverage guarantees, not posterior probabilities | `grep-avoid` | P5,P6 |
| S297 | uncertainty-quantification-core | `SKILL.md:345` | Do not use single-sample confidence for high-stakes decisions without conformal coverage bounds | `grep-avoid` | P5,P6 |
| S298 | uncertainty-quantification-core | `SKILL.md:346` | Do not skip calibration evaluation when deploying LLMs on personal data — DPDP Act 2023 §4 accuracy obligations apply | `grep-avoid` | P5,P6 |
| S299 | agent-reliability-core | `SKILL.md:26` | Each agent node v_i carries component scores sourced from the six upstream skills in this domain. Do not re-derive these metrics here; instead reference them: | `grep-avoid` | P5,P6 |
| S300 | agent-reliability-core | `SKILL.md:210` | Do not use string equality for `semantic_equiv`; instead use NLI entailment or embedding cosine similarity above a threshold θ_agree (typically 0.85). See self-consistency-core for the CS metric derivation. | `grep-avoid` | P5,P6 |
| S301 | agent-reliability-core | `SKILL.md:552` | 1. Always import component scores from the correct upstream skill. Do not re-derive NLI entailment, ECE, RAGAS faithfulness, SummaC, majority vote CS, or output contract formulas — reference the skill where each is defined. | `grep-avoid` | P5,P6 |
| S302 | agent-reliability-core | `SKILL.md:557` | 6. Do not apply the simple majority threshold n ≥ 2f + 1 when BFT robustness is needed — use n ≥ 3f + 1. | `grep-avoid` | P5,P6 |
| S303 | agent-reliability-core | `SKILL.md:563` | Do not implement full policy-iteration POMDP optimization for simple 2-state {H, ¬H} monitoring. The threshold policy described in Section 3.3 is near-optimal for this binary state space and runs in O(1) per observation. Full POMDP solving  | `grep-avoid` | P5,P6 |
| S304 | agent-reliability-core | `SKILL.md:564` | Do not use arithmetic mean to aggregate the four RS components. As shown in M5, arithmetic mean masks catastrophic single-dimension failures. The geometric mean is mandatory. | `grep-avoid` | P5,P6 |
| S305 | agent-reliability-core | `SKILL.md:565` | Do not use string-equality matching for semantic consensus among agents. Use NLI entailment or embedding cosine similarity with θ_agree ≥ 0.85 as defined in self-consistency-core. | `grep-avoid` | P5,P6 |
| S306 | agent-reliability-core | `SKILL.md:566` | Do not run adversarial probe suites with fewer than 223 probes per category if the goal is detecting a 5 pp hallucination rate increase at 80% power. Underpowered suites produce unreliable audit conclusions. | `grep-avoid` | P5,P6 |
| S307 | agent-reliability-core | `SKILL.md:567` | Do not deploy multi-agent pipelines to child-facing contexts with RS < 0.90. DPDP Act 2023 §9(3) and MeitY RAISE Sutra 1 both impose stricter reliability obligations for minors. | `grep-avoid` | P5,P6 |
| S308 | agent-reliability-core | `SKILL.md:568` | Do not confuse the BFT threshold (n ≥ 3f + 1) with simple majority (n ≥ 2f + 1). In adversarial LLM deployment scenarios, Byzantine impersonation is a realistic threat and requires the stronger threshold. | `grep-avoid` | P5,P6 |
| S309 | output-contract-core | `SKILL.md:175` | Do not rely solely on post-generation validation for structural compliance — constrained decoding eliminates structural violations completely at near-zero latency overhead | `grep-avoid` | P5,P6 |
| S310 | output-contract-core | `SKILL.md:176` | Do not set max_retries > 3 without monitoring for feedback loops (model repeatedly generating same violation) | `grep-avoid` | P5,P6 |
| S311 | output-contract-core | `SKILL.md:177` | Do not use constrained decoding for open-ended creative generation — reduces entropy, potentially harming output quality | `grep-avoid` | P5,P6 |
| S312 | loop-engineering-core | `SKILL.md:337` | **Do NOT re-teach Domain 50 (harness-engineering) runtime mechanics.** Stop conditions *firing*, the disjunctive stop predicate evaluation, finishReason taxonomies, token-budget metering, retry/backoff, and circuit breakers are D50 (stop-co | `grep-avoid` | advisory |
| S313 | loop-engineering-core | `SKILL.md:338` | Do not certify composed/nested loops from per-stage spectral radii — ρ is not sub-multiplicative; defer to loop-composition-core's norm-certificate method. | `grep-avoid` | advisory |
| S314 | loop-engineering-core | `SKILL.md:339` | Do not claim convergence from a plateaued score alone; a plateau with q̂ ≈ 1 may be oscillation at constant amplitude, not convergence. | `grep-avoid` | advisory |
| S315 | loop-engineering-core | `SKILL.md:340` | Do not guess q — estimate q̂ from at least two successive step distances, and re-estimate as the loop runs. | `grep-avoid` | advisory |
| S316 | loop-engineering-core | `SKILL.md:341` | Do not present the a-priori budget as exact; it is an upper bound, and it collapses if the contraction assumption breaks mid-run. | `grep-avoid` | advisory |
| S317 | loop-engineering-core | `SKILL.md:342` | Do not invent evaluation maps that are pure proxies (test-pass only, length only) without flagging Goodhart drift and pointing to evaluation-feedback-loops-core. | `grep-avoid` | advisory |
| S318 | loop-engineering-core | `SKILL.md:343` | Do not design fixed-n loops where an evaluator-gated exit is available and cheap — fixed-n discards the information E provides (Area 1.8 vs 1.2 contrast). | `grep-avoid` | advisory |
| S319 | loop-engineering-core | `SKILL.md:344` | Do not perform optimal-stopping analysis here (secretary rule, OSLA, Gittins) — that is loop-termination-safety-core's scope. | `grep-avoid` | advisory |
| S320 | loop-composition-core | `SKILL.md:204` | 1. **Nesting rule.** If X_in is unreachable from some inner state the outer loop can produce, the outer loop NEVER regains control from that iteration — outer reachability requires inner reachability from EVERY state the outer body can hand | `grep-avoid` | advisory |
| S321 | loop-composition-core | `SKILL.md:289` | 3. NEVER certify composed stability from per-stage spectral radii — always demand the single-norm certificate protocol or a whole-composition ρ̂ measurement (M2). | `grep-avoid` | advisory |
| S322 | loop-composition-core | `SKILL.md:299` | **Do NOT re-teach Domain 50 (harness-engineering) runtime mechanics.** The disjunctive runtime stop predicate, finishReason taxonomy, budget METERING, retry/backoff, and circuit breakers are D50 (stop-condition-budget-control-core and relat | `grep-avoid` | advisory |
| S323 | loop-composition-core | `SKILL.md:300` | Do not multiply spectral radii across stages — ρ(AB) ≰ ρ(A)ρ(B); the M2 nilpotent counterexample (ρ = 0, 0 → ρ(AB) = 4) shows the certificate can be unboundedly wrong. | `grep-avoid` | advisory |
| S324 | loop-composition-core | `SKILL.md:301` | Do not multiply q̂ estimates measured in different metrics or on different artifact spaces. | `grep-avoid` | advisory |
| S325 | loop-composition-core | `SKILL.md:302` | Do not conjoin a safety cap with a quality exit (`quality ∧ cap` never fires early) — caps are disjoined. | `grep-avoid` | advisory |
| S326 | loop-composition-core | `SKILL.md:303` | Do not assume the composed loop's fixed point equals either stage's fixed point — impose preservation invariants explicitly when stage-1 properties must survive stage 2. | `grep-avoid` | advisory |
| S327 | loop-composition-core | `SKILL.md:304` | Do not ship a nested design without its worst-case budget product — per-loop caps alone hide multiplicative blowup (3×3×5×8 = 360). | `grep-avoid` | advisory |
| S328 | loop-composition-core | `SKILL.md:305` | Do not assume an inner loop's exit is reachable from every outer handoff state just because it was reachable in isolation. | `grep-avoid` | advisory |
| S329 | loop-composition-core | `SKILL.md:306` | Do not translate a design across frameworks by primitive-renaming alone — exit semantics and budget counters differ (M6) and the reachability audit must be redone. | `grep-avoid` | advisory |
| S330 | loop-composition-core | `SKILL.md:307` | Do not do single-loop convergence proofs here — that is loop-convergence-mathematics-core; this skill composes certificates, it does not originate them. | `grep-avoid` | advisory |
| S331 | loop-pattern-selection-core | `SKILL.md:330` | 2. Do not present the observability/verifiability/reversibility/horizon axes as literature-established taxonomy — they are first-principles, validated by loop-mathematics-expert (§2 provenance label); misattributing them to the dossier is a | `grep-avoid` | advisory |
| S332 | loop-pattern-selection-core | `SKILL.md:331` | 3. Do not proceed with AHP weights whose CR ≥ 0.10 — re-elicit the pairwise judgments; inconsistent weights produce unauditable rankings. | `grep-avoid` | advisory |
| S333 | loop-pattern-selection-core | `SKILL.md:332` | 4. Do not choose patterns by cost (M6) before screening (M1) — a cheap pattern that fails a hard axis requirement (e.g., Self-Refine on an unverifiable task) is the exact architectural failure mode this skill exists to prevent (Goodhart dri | `grep-avoid` | advisory |
| S334 | loop-pattern-selection-core | `SKILL.md:333` | 5. Do not let UCB1 substitute for retirement — UCB1 never permanently drops an arm; retirement is the separate Gittins decision of M4 with hysteresis. | `grep-avoid` | advisory |
| S335 | loop-pattern-selection-core | `SKILL.md:334` | 6. Do not implement the pattern internals here — ReAct/Reflexion/ToT/LATS mechanics live in agentic-loop-patterns-core and tree-search-loops-core; this skill chooses among them. | `grep-avoid` | advisory |
| S336 | loop-pattern-selection-core | `SKILL.md:335` | 7. Do not own runtime stop conditions, retries, or budget enforcement for the selected pattern — D50 (stop-condition-budget-control-core and the harness skills) enforces what this skill selects. | `grep-avoid` | advisory |
| S337 | loop-pattern-selection-core | `SKILL.md:336` | 8. Do not quote convergence-rate constants (q, ρ, |λ₂|) without stating how they were estimated and how sensitive the pattern verdict is to their error (M6). | `grep-avoid` | advisory |
| S338 | agent-loop-lifecycle-core | `SKILL.md:559` | 1. Do not claim a loop "always terminates because the model will eventually answer" — that is the conditional contraction argument; termination must rest on the unconditional `T_max` bound. | `grep-avoid` | advisory |
| S339 | agent-loop-lifecycle-core | `SKILL.md:560` | 2. Do not conflate `aborted` with `stop`. A run cut off at `T_max` did not produce a vetted final answer; surfacing it as a normal completion hides truncation. | `grep-avoid` | advisory |
| S340 | agent-loop-lifecycle-core | `SKILL.md:561` | 3. Do not put continue/stop authority in the model. The model requests actions; the harness decides whether to iterate. Letting the model "promise to stop" is not a halting guarantee. | `grep-avoid` | advisory |
| S341 | agent-loop-lifecycle-core | `SKILL.md:562` | 4. Do not size `T_max` by guessing. Use `T_max ≥ ln(1/δ)/ln(1/(1−p))` from the truncated-geometric survival function; a too-small bound inflates the abort rate, a too-large one invites quadratic context-cost blow-up. | `grep-avoid` | advisory |
| S342 | agent-loop-lifecycle-core | `SKILL.md:563` | 5. Do not ignore the quadratic context-replay cost when reasoning about long loops — cumulative input is `Θ(T²)`, so doubling `E[T]` quadruples replay cost, not doubles it. | `grep-avoid` | advisory |
| S343 | agent-loop-lifecycle-core | `SKILL.md:564` | 6. Do not model expected turns with a non-geometric ad-hoc average; under constant per-turn stop probability the count is geometric with `E[T] = 1/p`, `Var[T] = (1−p)/p²`. | `grep-avoid` | advisory |
| S344 | agent-loop-lifecycle-core | `SKILL.md:565` | 7. Do not treat a tool failure as a fatal loop error by default — return it as an observation and let the model's policy decide, reserving fatal handling for an explicit retry cap. | `grep-avoid` | advisory |
| S345 | agent-loop-lifecycle-core | `SKILL.md:566` | 8. Do not assert one framework's finishReason semantics apply universally. `{stop, length, tool-calls, aborted}` is the Vercel AI SDK enumeration; other SDKs map onto this taxonomy but may name states differently. | `grep-avoid` | advisory |
| S346 | tool-call-mediation-core | `SKILL.md:85` | After ALLOW + valid arguments, the harness invokes the tool implementation. Dispatch should be bounded (timeout) and isolated (appropriate permissions/sandbox) — a hung or runaway tool must not stall the loop. | `grep-avoid` | advisory |
| S347 | tool-call-mediation-core | `SKILL.md:224` | **Treating tool dispatch as unbounded, letting a hung tool call block the loop indefinitely**: §4.1 states dispatch "should be bounded (timeout) and isolated (appropriate permissions/sandbox) — a hung or runaway tool must not stall the loop | `grep-avoid` | advisory |
| S348 | tool-call-mediation-core | `SKILL.md:246` | Do not let the model approve, validate, or enforce permissions on its own tool calls — that is not mediation. | `grep-avoid` | advisory |
| S349 | tool-call-mediation-core | `SKILL.md:247` | Do not dispatch arguments that fail schema validation, and do not "coerce" malformed arguments through a permissive schema. | `grep-avoid` | advisory |
| S350 | tool-call-mediation-core | `SKILL.md:248` | Do not raise tool errors as harness crashes — shape them into tool-result observations so the model can recover. | `grep-avoid` | advisory |
| S351 | tool-call-mediation-core | `SKILL.md:249` | Do not overload one agent with many near-duplicate tools; do not present the 15–20 / <80% figure as a mathematically proven constant. | `grep-avoid` | advisory |
| S352 | tool-call-mediation-core | `SKILL.md:250` | Do not rely on the model's good behavior for loop termination — enforce retry caps and approval timeouts in the harness. | `grep-avoid` | advisory |
| S353 | tool-call-mediation-core | `SKILL.md:251` | Do not fabricate an India regulatory layer for this skill; do not conflate mediation logging with the trace/replay DPDP §4 obligation. | `grep-avoid` | advisory |
| S354 | stop-condition-budget-control-core | `SKILL.md:75` | The single-token-generation `length` reason (model hit `max_tokens` on one completion) is distinct from the *loop-level* budget guard `tokens_t ≥ B` (cumulative across all turns), though both surface as truncation. The harness must not conf | `grep-avoid` | advisory |
| S355 | stop-condition-budget-control-core | `SKILL.md:545` | **Conflating the single-turn `length` finishReason with the loop-level budget guard `tokens_t ≥ B`**: §2.2 states these are distinct and "the harness must not conflate them: `length` on one turn may be recoverable by continuing; `tokens_t ≥ | `grep-avoid` | advisory |
| S356 | stop-condition-budget-control-core | `SKILL.md:567` | Do not run an agent loop with only the `isFinal` guard — without a finite `T_max`/`B` the loop has no worst-case termination guarantee (M1). | `grep-avoid` | advisory |
| S357 | stop-condition-budget-control-core | `SKILL.md:568` | Do not report a completed task as `aborted` because the turn cap also tripped on the final turn — `isFinal` must win the precedence tie (§2.3). | `grep-avoid` | advisory |
| S358 | stop-condition-budget-control-core | `SKILL.md:569` | Do not model cumulative context-replay cost as linear — it is quadratic `(c/2)T²`; under-budgeting follows from getting this wrong. | `grep-avoid` | advisory |
| S359 | stop-condition-budget-control-core | `SKILL.md:570` | Do not summarize short runs — below `T_min = sqrt(2·C_s/(ρc))` the one-time summarization cost is never recouped (M6). | `grep-avoid` | advisory |
| S360 | stop-condition-budget-control-core | `SKILL.md:571` | Do not copy the 30K-token / 60%-reduction vendor figures as if universal — derive the threshold and reduction from your measured `c`, `ρ`, `C_s`. | `grep-avoid` | advisory |
| S361 | stop-condition-budget-control-core | `SKILL.md:572` | Do not conflate rate limits with budget limits — a run can satisfy one and violate the other; enforcing only one leaves the other axis unguarded (M5). | `grep-avoid` | advisory |
| S362 | stop-condition-budget-control-core | `SKILL.md:573` | Do not treat `length` (single-completion truncation) and `tokens_t ≥ B` (cumulative loop budget) as the same stop reason — they have different recovery semantics (§2.2). | `grep-avoid` | advisory |
| S363 | retry-backoff-circuit-breaker-core | `SKILL.md:440` | Do not retry non-transient errors (4xx auth/validation, 404). Retrying a deterministic failure wastes the entire retry budget and delays the model's recovery decision (Section 1.2). | `grep-avoid` | advisory |
| S364 | retry-backoff-circuit-breaker-core | `SKILL.md:441` | Do not use a fixed-interval retry for a fleet of clients — it synchronizes the herd and re-creates the load spike. Use capped exponential backoff (Section 2, M1). | `grep-avoid` | advisory |
| S365 | retry-backoff-circuit-breaker-core | `SKILL.md:442` | Do not use deterministic backoff without jitter when many clients can fail simultaneously. Per M2, deterministic backoff is the `m = 1` (maximal-collision) limit; it guarantees the thundering herd it was meant to prevent. | `grep-avoid` | advisory |
| S366 | retry-backoff-circuit-breaker-core | `SKILL.md:443` | Do not omit the cap on either the backoff delay or the retry count. An uncapped `2^n` schedule reaches hours within ~12 retries; an uncapped retry count loops forever on a permanent failure. | `grep-avoid` | advisory |
| S367 | retry-backoff-circuit-breaker-core | `SKILL.md:444` | Do not treat the circuit breaker as a retry mechanism or vice versa. Retry assumes the dependency will succeed on a repeat; the breaker assumes it will not and stops trying. They compose (retry inside CLOSED) but solve different problems. | `grep-avoid` | advisory |
| S368 | retry-backoff-circuit-breaker-core | `SKILL.md:445` | Do not set the breaker threshold `θ` close to the baseline failure rate `r_0` with a small window `N` — per M5 this produces frequent false trips on ordinary transient noise. Size `(θ, N)` from the binomial tail. | `grep-avoid` | advisory |
| S369 | retry-backoff-circuit-breaker-core | `SKILL.md:446` | Do not retry *through* an open circuit. Once OPEN, calls must fail fast; issuing retries against an OPEN breaker defeats the blast-radius bound (M6). | `grep-avoid` | advisory |
| S370 | retry-backoff-circuit-breaker-core | `SKILL.md:447` | Do not present the 2/8/30 sequence or any specific thresholds as canonical. They are empirical (Athenic; Fastio). Derive the general forms. | `grep-avoid` | advisory |
| S371 | agent-routing-dispatch-policy-core | `SKILL.md:485` | 1. Do not treat deterministic and dynamic routing as unrelated mechanisms — both are `argmax score`; a lookup table is the degenerate indicator scorer. Reason about them on one spectrum. | `grep-avoid` | advisory |
| S372 | agent-routing-dispatch-policy-core | `SKILL.md:486` | 2. Do not route greedily on immediate fit when the route changes downstream state — that is the `γ=0` corner of the MDP and ignores the Q-value's discounted-consequence term. | `grep-avoid` | advisory |
| S373 | agent-routing-dispatch-policy-core | `SKILL.md:487` | 3. Do not commit the `argmax` route under a diffuse belief. Routing on a low-confidence guessed task type wastes a route on the wrong specialist; escalate/clarify instead (M3 abstention). | `grep-avoid` | advisory |
| S374 | agent-routing-dispatch-policy-core | `SKILL.md:488` | 4. Do not claim two subtasks run in parallel without proving DAG-incomparability. A hidden transitive dependency (`u ⤳ v` via an intermediate) makes them sequential and a parallel schedule produces undefined-data bugs. | `grep-avoid` | advisory |
| S375 | agent-routing-dispatch-policy-core | `SKILL.md:489` | 5. Do not promise a speedup by adding workers when the workflow is critical-path-bound. Past the critical path, extra workers idle; the makespan floor is the longest weighted path. | `grep-avoid` | advisory |
| S376 | agent-routing-dispatch-policy-core | `SKILL.md:490` | 6. Do not size a supervisor pool below the stability threshold `c > λ/μ` (`ρ ≥ 1`) — the dispatch queue then grows without bound and subtask latency diverges, even though correctness is unaffected. | `grep-avoid` | advisory |
| S377 | agent-routing-dispatch-policy-core | `SKILL.md:491` | 7. Do not pile candidate handlers/tools into one router. Regret grows with `√K` (and tool-selection accuracy degrades past ~15–20 tools); prefer few, well-differentiated specialists (small supervisor-worker fan-out). | `grep-avoid` | advisory |
| S378 | agent-routing-dispatch-policy-core | `SKILL.md:492` | 8. Do not assume a learned router is always better than a table. A *correct* deterministic table has zero regret; a learned router pays `O(√(KT log T))` while exploring. Learning wins only when the task distribution is unforeseeable or shif | `grep-avoid` | advisory |
| S379 | agent-routing-dispatch-policy-core | `SKILL.md:493` | 9. Do not conflate a handoff with a tool call. A handoff rebinds the active agent (and the loop's policy `π`); a tool call / agent-as-tool returns control to the caller. Mis-modeling this loses track of who decides WHAT next. | `grep-avoid` | advisory |
| S380 | gate-calibration-scoring-core | `SKILL.md:33` | Each factor is normalized to `[0, 1]`, where `1` means "fully supports auto-approve" and `0` means "must not auto-approve": | `grep-avoid` | advisory |
| S381 | gate-calibration-scoring-core | `SKILL.md:62` | A subtlety a future reader must not miss:** at the currently provisional values `floor = 0.5` and `τ_auto = 0.85`, the floor rule is mathematically **subsumed** by the threshold rule for this 4-factor geometric mean whenever all factors are | `grep-avoid` | advisory |
| S382 | gate-calibration-scoring-core | `SKILL.md:106` | Hard constraint, not a suggestion, stated here and repeated in M1/M4/M5:** this skill's decision output MUST initially run in **LOG-ONLY (shadow) mode** — compute and log the full GACS decision record (§7) at every Phase 1.5 and Phase 5 gat | `exec` | advisory |
| S383 | gate-calibration-scoring-core | `SKILL.md:199` | The published MCDM literature draws a formal distinction between **compensatory** fusion (an arithmetic mean, where strength in one criterion can offset weakness in another) and **noncompensatory** fusion (a geometric mean, where an individ | `advisory` | advisory |
| S384 | gate-calibration-scoring-core | `SKILL.md:389` | Do not describe or apply GACS as a mechanism for removing human oversight — it removes a redundant wait once oversight's own conditions are already met, and only for gates whose criteria are already machine-checkable. | `grep-avoid` | advisory |
| S385 | gate-calibration-scoring-core | `SKILL.md:390` | Do not let a calling agent act on (rather than merely log) a GACS decision before the shadow-mode exit condition in §6 is satisfied. | `grep-avoid` | advisory |
| S386 | gate-calibration-scoring-core | `SKILL.md:391` | Do not fuse the four factors with an arithmetic mean, a weighted average, or any other compensatory combination rule — the geometric mean's noncompensatory property is the entire point (§8 M2–M3). | `grep-avoid` | advisory |
| S387 | gate-calibration-scoring-core | `SKILL.md:392` | Do not drop the explicit per-factor floor check on the reasoning that the geometric mean alone suffices — keep it explicit even where currently numerically subsumed (§3, §8 M2). | `grep-avoid` | advisory |
| S388 | gate-calibration-scoring-core | `SKILL.md:393` | Do not present `τ_auto = 0.85` or the `0.5` floor as final, research-derived constants — both are provisional pending `harness-mathematics-expert`'s work. | `grep-avoid` | advisory |
| S389 | gate-calibration-scoring-core | `SKILL.md:394` | Do not skip the log record for an AUTO-APPROVE decision, and do not omit any of the required §7 fields. | `grep-avoid` | advisory |
| S390 | gate-calibration-scoring-core | `SKILL.md:395` | Do not recompute `S_RS` from scratch or re-derive `S_con`'s DeGroot/Byzantine consensus mathematics inside this skill's own guidance — cite the owning skill/agent instead. | `grep-avoid` | advisory |
| S391 | gate-calibration-scoring-core | `SKILL.md:396` | Do not extend this skill's calibration pattern to Phase 7/8-style routing gates or to any gate whose criteria are not already a machine-checkable artifact the pipeline produces today. | `grep-avoid` | advisory |
| S392 | multi-objective-cost-optimization-core | `SKILL.md:475` | 1. Do not recommend a **dominated** model tier - one that is no better on any axis and worse on some (M1). Only Pareto-optimal tiers are candidates. | `grep-avoid` | advisory |
| S393 | multi-objective-cost-optimization-core | `SKILL.md:476` | 2. Do not assume **weighted-sum scalarization can reach every trade-off** - it is blind to non-convex (dented) frontier regions (M2). Use the epsilon-constraint (M3) when a mid-tier model is best only in a non-convex band. | `grep-avoid` | advisory |
| S394 | multi-objective-cost-optimization-core | `SKILL.md:477` | 3. Do not encode a **hard accuracy floor as a soft weight** - a weight can be out-traded by cost/latency; the floor must be an epsilon-constraint (M3) so it can never be violated to save budget. | `grep-avoid` | advisory |
| S395 | multi-objective-cost-optimization-core | `SKILL.md:478` | 4. Do not route **always-Opus** (wasteful - ignores the `S = q*(1-kappa)` saving) nor **always-Sonnet** (fails complex tasks below the accuracy floor). Use the complexity x budget threshold (ADR-4 / M5). | `grep-avoid` | advisory |
| S396 | multi-objective-cost-optimization-core | `SKILL.md:479` | 5. Do not score routes **greedily on one-step reward** when choices are sequentially coupled - use the Q-value (M5); a cheap wrong step can cost more rework than the upgrade it skipped. | `grep-avoid` | advisory |
| S397 | multi-objective-cost-optimization-core | `SKILL.md:480` | 6. Do not commit a confident **cheap route under a diffuse complexity belief** (POMDP, M5) - probe or escalate instead. | `grep-avoid` | advisory |
| S398 | multi-objective-cost-optimization-core | `SKILL.md:481` | 7. Do not pile **many model arms or a high-dimensional context** into the bandit - regret grows with arm count and `sqrt(d)` (M4); keep arms few and well-separated, features minimal. | `grep-avoid` | advisory |
| S399 | multi-objective-cost-optimization-core | `SKILL.md:482` | 8. Do not route **PII-bearing context to a cheaper external model to save budget** - DPDP s4 forbids it; restrict to the approved in-tenant model and record the override. Cost never overrides isolation. | `grep-avoid` | advisory |
| S400 | multi-objective-cost-optimization-core | `SKILL.md:483` | 9. Do not skip the **audit log** of a model-switch decision - CERT-In s6(a) requires every switch be reconstructable; use an injected event id (not wall-clock) so the record is deterministic and replayable. | `grep-avoid` | advisory |
| S401 | multi-objective-cost-optimization-core | `SKILL.md:484` | 10. Do not present vendor cost ratios or the 40%/56% figures as **universal constants** - they are illustrative instantiations of the saving law; derive each deployment's own from measured `q` and `kappa`. | `grep-avoid` | advisory |
| S402 | dag-workflow-formalization-core | `SKILL.md:166` | Do not present message-passing and shared-state graphs as interchangeable or as differing only in implementation detail — they answer "what can a node see" differently in a way that changes correct reasoning about the workflow (M1). | `grep-avoid` | P3 |
| S403 | dag-workflow-formalization-core | `SKILL.md:167` | Do not describe a conditional edge's routing function informally without stating that it makes the declared graph a strict superset of the executed graph in general (M2). | `grep-avoid` | P3 |
| S404 | dag-workflow-formalization-core | `SKILL.md:168` | Do not state Kahn's algorithm's linear-time complexity without deriving it from the per-node-once-removed and per-edge-once-examined argument (M3). | `grep-avoid` | P3 |
| S405 | dag-workflow-formalization-core | `SKILL.md:169` | Do not assert the acyclicity theorem without reproducing at least the contradiction proof for the "only if" direction (M4). | `grep-avoid` | P3 |
| S406 | dag-workflow-formalization-core | `SKILL.md:170` | Do not claim a cyclic workflow graph terminates "because most workflows do" — termination for a cyclic graph is a runtime/semantic property requiring an explicit guard, never a free structural guarantee (M5). | `grep-avoid` | P3 |
| S407 | dag-workflow-formalization-core | `SKILL.md:171` | Do not claim two nodes can run in parallel based on "they look independent" — always check the formal incomparability condition (no path either direction) before asserting parallel-safety (M6). | `grep-avoid` | P3 |
| S408 | dag-workflow-formalization-core | `SKILL.md:172` | Do not re-derive LangGraph-specific implementation syntax that belongs to `langgraph-core`. | `grep-avoid` | P3 |
| S409 | state-merge-reduce-semantics-core | `SKILL.md:139` | Do not present a custom reducer example without explicitly checking or stating its associativity/commutativity properties (M4) — this is the single most important discipline this skill enforces. | `grep-avoid` | P3 |
| S410 | state-merge-reduce-semantics-core | `SKILL.md:140` | Do not claim a reducer "solves" the nondeterminism problem merely because it replaces raw LWW — verify the algebraic properties before making that claim (M4 Part 3). | `grep-avoid` | P3 |
| S411 | state-merge-reduce-semantics-core | `SKILL.md:141` | Do not treat APPEND as unconditionally order-independent — it is associative but not commutative, and requires a deterministic combination order to remain safe (M4 Part 4). | `grep-avoid` | P3 |
| S412 | state-merge-reduce-semantics-core | `SKILL.md:142` | Do not re-derive or duplicate LangGraph's concrete reducer syntax (`Annotated[...]`, `add_messages`, `operator.add`) — cross-reference `langgraph-core` instead. | `grep-avoid` | P3 |
| S413 | state-merge-reduce-semantics-core | `SKILL.md:143` | Do not conflate this skill's merge-correctness theory with the separate concern of how fan-in barriers are detected or implemented — cross-reference `fan-out-fan-in-synchronization-core` for that. | `grep-avoid` | P3 |
| S414 | state-merge-reduce-semantics-core | `SKILL.md:144` | Do not present the BSP/Pregel grounding as a loose analogy — it is a structural correspondence and should be derived as such (M5). | `grep-avoid` | P3 |
| S415 | graph-cycle-taxonomy-loop-delegation-core | `SKILL.md:136` | Do not derive Lyapunov stability, contraction-mapping fixed-point theorems, optimal-stopping theory, PID gain tuning, bandit/UCT regret bounds, or Byzantine consensus (`3f+1`) math directly in this domain — always delegate to Domain 51's `l | `grep-avoid` | P3 |
| S416 | graph-cycle-taxonomy-loop-delegation-core | `SKILL.md:137` | Do not present the DAG termination-for-free guarantee (owned by `dag-workflow-formalization-core`) as if this skill derived it independently — it is used as given and cross-referenced, not re-proven. | `grep-avoid` | P3 |
| S417 | graph-cycle-taxonomy-loop-delegation-core | `SKILL.md:138` | Do not present a bare convergence predicate as a sufficient termination guard without the paired iteration-count fallback (M3). | `grep-avoid` | P3 |
| S418 | graph-cycle-taxonomy-loop-delegation-core | `SKILL.md:139` | Do not assert the condensation graph is acyclic without reproducing the maximality-contradiction proof (M4) — the claim is a theorem, not a convention, and the proof is what makes the domain boundary rigorous. | `grep-avoid` | P3 |
| S419 | graph-cycle-taxonomy-loop-delegation-core | `SKILL.md:140` | Do not resolve the deferred D50/D51 tie-break-analogue question (M6) — it is explicitly out of scope for this skill and belongs to a later decision-tree-wiring phase. | `grep-avoid` | P3 |
| S420 | langgraph-core | `SKILL.md:589` | Do not use `AgentExecutor` from LangChain; use LangGraph for complex agent patterns | `grep-avoid` | P3 |
| S421 | langgraph-core | `SKILL.md:590` | Do not build graphs without a checkpointer when state persistence is needed | `grep-avoid` | P3 |
| S422 | langgraph-core | `SKILL.md:591` | Do not ignore `recursion_limit`; infinite loops will exhaust resources | `grep-avoid` | P3 |
| S423 | langgraph-core | `SKILL.md:592` | Do not mix up `interrupt_before` and `interrupt_after` semantics | `grep-avoid` | P3 |
| S424 | langgraph-core | `SKILL.md:593` | Do not create overly complex single graphs; use subgraphs for modularity | `grep-avoid` | P3 |
| S425 | langgraph-core | `SKILL.md:594` | Do not hardcode thread_ids; generate unique IDs per conversation | `grep-avoid` | P3 |
| S426 | langgraph-core | `SKILL.md:595` | Do not skip graph visualization during development; it catches structural issues early | `grep-avoid` | P3 |
| S427 | langgraph-core | `SKILL.md:596` | Do not use `MessageGraph` for applications needing custom state beyond messages | `grep-avoid` | P3 |
| S428 | fan-out-fan-in-synchronization-core | `SKILL.md:12` | Fan-out/fan-in is one of the most common shapes in a multi-node AI workflow graph — one node dispatches several parallel branches, and a downstream node collects their outputs before continuing. Treated informally, it looks like a convenien | `advisory` | advisory |
| S429 | fan-out-fan-in-synchronization-core | `SKILL.md:54` | The requirement, stated precisely.** By default, a fan-in node MUST implement a synchronization barrier: execution does not proceed past the fan-in node until every upstream fan-out branch has completed, UNLESS the design has explicitly and | `grep-require` | advisory |
| S430 | fan-out-fan-in-synchronization-core | `SKILL.md:125` | 10. Do not re-derive MapReduce's or Cilk's or ForkJoinPool's internal mechanics beyond what M1 establishes — they are cited as grounding for the fork-join formalization, not as topics this skill teaches in depth. | `grep-avoid` | advisory |
| S431 | fan-out-fan-in-synchronization-core | `SKILL.md:129` | Do not describe `pipeline()` as a variant of fan-out/fan-in — it is a different concurrency model entirely (M3). | `grep-avoid` | advisory |
| S432 | fan-out-fan-in-synchronization-core | `SKILL.md:130` | Do not conflate barrier correctness (when the merge runs) with reducer correctness (what the merge computes) — they are independent properties, and only the former is this skill's subject (M2). | `grep-avoid` | advisory |
| S433 | fan-out-fan-in-synchronization-core | `SKILL.md:131` | Do not present speculative/race-based fan-in as the default or as interchangeable with barrier semantics — it is an explicit, consciously-chosen alternative (M5). | `grep-avoid` | advisory |
| S434 | fan-out-fan-in-synchronization-core | `SKILL.md:132` | Do not treat `Send`-based dynamic fan-out as exempt from M2's join requirement merely because N is runtime-determined (M4). | `grep-avoid` | advisory |
| S435 | fan-out-fan-in-synchronization-core | `SKILL.md:133` | Do not invent fan-out branch counts, timing numbers, or provider names not present in a given scenario. | `grep-avoid` | advisory |
| S436 | fan-out-fan-in-synchronization-core | `SKILL.md:134` | Do not re-derive `dag-workflow-formalization-core`'s incomparability proof or `state-merge-reduce-semantics-core`'s reducer machinery — cross-reference both as given (M6, M2). | `grep-avoid` | advisory |
| S437 | dynamic-routing-supervisor-pattern-core | `SKILL.md:142` | Do not conflate this skill's graph-level agent-to-agent routing with Domain 50's single-agent tool-mediation routing — state the M6 distinction explicitly whenever "routing" is ambiguous, never assume context resolves it. | `grep-avoid` | advisory |
| S438 | dynamic-routing-supervisor-pattern-core | `SKILL.md:143` | Do not present dynamic dispatch (Mechanism 2) as strictly superior to conditional edges (Mechanism 1) without the coupling-strength tradeoff (M2) — loose coupling is not a free win. | `grep-avoid` | advisory |
| S439 | dynamic-routing-supervisor-pattern-core | `SKILL.md:144` | Do not describe a routed workflow's behavior by reading only its declared graph, without the CFG-analogy caveat (M3) that the declared graph is a superset, not a per-run description. | `grep-avoid` | advisory |
| S440 | dynamic-routing-supervisor-pattern-core | `SKILL.md:145` | Do not treat M4's reachability/termination invariant as a new correctness requirement specific to routing — it is the same DAG-or-guarded-cycle invariant this domain already establishes elsewhere, applied to a routing-superset graph. | `grep-avoid` | advisory |
| S441 | dynamic-routing-supervisor-pattern-core | `SKILL.md:146` | Do not present LLM-judged routing as equally reliable to deterministic rule-based routing without the compounding-variance argument (M5). | `grep-avoid` | advisory |
| S442 | dynamic-routing-supervisor-pattern-core | `SKILL.md:147` | Do not re-derive `graph-cycle-taxonomy-loop-delegation-core`'s cycle-guard machinery, `dag-workflow-formalization-core`'s edge formalism, or `langgraph-core`'s implementation syntax — cross-reference each rather than duplicating or inventin | `grep-avoid` | advisory |
| S443 | hierarchical-subgraph-agent-handoff-core | `SKILL.md:122` | Do not present the graph-edge-versus-handoff distinction as always cleanly separable in actual running framework code — the M5 blurring in LangGraph's Command-based implementation is real and must be stated whenever the practical (as oppose | `grep-avoid` | advisory |
| S444 | hierarchical-subgraph-agent-handoff-core | `SKILL.md:123` | Do not treat sub-graph nesting as justified by only one of the four M2 arguments — all four are independently sufficient and should be presented together when the architectural case is being made. | `grep-avoid` | advisory |
| S445 | hierarchical-subgraph-agent-handoff-core | `SKILL.md:124` | Do not describe the OpenAI Agents SDK handoff mechanism in vague terms when the concrete M3 facts (the `transfer_to_X` tool call, the collapse-into-single-prefixed-context-message behavior, the March 2025 / SDK v0.6.0 November 2025 sourcing | `grep-avoid` | advisory |
| S446 | hierarchical-subgraph-agent-handoff-core | `SKILL.md:125` | Do not re-derive convergence mathematics (DeGroot, Byzantine 3f+1) that belongs to Domain 51 — always cross-reference instead. | `grep-avoid` | advisory |
| S447 | hierarchical-subgraph-agent-handoff-core | `SKILL.md:126` | Do not conflate this skill's structural handoff-mechanism question with the dynamic-routing mechanism's own design space (router-function construction, supervisor scoring) — cross-reference `dynamic-routing-supervisor-pattern-core` instead  | `grep-avoid` | advisory |
| S448 | multi-agent-cycle-safety-deadlock-core | `SKILL.md:133` | Do not conflate livelock and classical deadlock, or use them interchangeably, even informally. | `grep-avoid` | advisory |
| S449 | multi-agent-cycle-safety-deadlock-core | `SKILL.md:134` | Do not present "circular wait" as a literal, unmodified instance of Coffman's deadlock conditions — always flag it as an analogy (M2). | `grep-avoid` | advisory |
| S450 | multi-agent-cycle-safety-deadlock-core | `SKILL.md:135` | Do not re-derive Tarjan SCC/condensation-graph construction, single-agent `(S,T,E,X)` loop theory, or handoff mechanics — cross-reference the owning sibling skill or Domain 51 agent instead. | `grep-avoid` | advisory |
| S451 | multi-agent-cycle-safety-deadlock-core | `SKILL.md:136` | Do not claim static detection alone certifies a cycle safe at runtime — always pair it with a runtime no-progress/allow-set monitor recommendation. | `grep-avoid` | advisory |
| S452 | multi-agent-cycle-safety-deadlock-core | `SKILL.md:137` | Do not invent numeric iteration-budget values not present in a given scenario when illustrating the compositional pitfall — use the stated local-budget values, or the 10×10 worked example when no scenario-specific values are given. | `grep-avoid` | advisory |
| S453 | graph-orchestration-framework-comparison-core | `SKILL.md:126` | Do not present the batch-DAG-scheduler mismatch as a single-property argument (acyclicity alone, or batch-cadence alone) — M3's derivation requires both independent properties to be genuinely conclusive. | `grep-avoid` | advisory |
| S454 | graph-orchestration-framework-comparison-core | `SKILL.md:127` | Do not present Temporal as simply "worse than LangGraph for agents" — its exactly-once durable-execution guarantee is a genuine capability LangGraph's state-graph model does not provide, and the complementary-layers pattern (M2) is the arch | `grep-avoid` | advisory |
| S455 | graph-orchestration-framework-comparison-core | `SKILL.md:128` | Do not invent framework version numbers, benchmark figures, or specific payload-ceiling values beyond what is stated here (the documented ~2MB gRPC constraint) without independently verifying them for the query at hand. | `grep-avoid` | advisory |
| S456 | graph-orchestration-framework-comparison-core | `SKILL.md:129` | Do not conflate this skill's engine-selection question with `dag-workflow-formalization-core`'s or `graph-cycle-taxonomy-loop-delegation-core`'s formal graph-theory questions — this skill answers "which engine," those skills answer "what do | `grep-avoid` | advisory |
| S457 | checkpointing-persistence-architecture-core | `SKILL.md:48` | Cross-reference `human-in-the-loop-interrupt-resume-core` (once authored) for the case where the "failure" is not a crash at all but a deliberate, unboundedly long pause for human input — the same non-idempotency argument applies: the syste | `advisory` | advisory |
| S458 | checkpointing-persistence-architecture-core | `SKILL.md:122` | 2. Always present M3's checkpoint-vs-durable-execution distinction as the flagship point when the topic of persistence, resilience, or failure recovery in a graph orchestration system arises — this is the single most important nuance in thi | `grep-require` | P3 |
| S459 | checkpointing-persistence-architecture-core | `SKILL.md:135` | Do not re-teach LangGraph's concrete checkpointer API (class names, method signatures, connection-string syntax) in this skill's own explanations — cross-reference `langgraph-core` instead. | `grep-avoid` | P3 |
| S460 | checkpointing-persistence-architecture-core | `SKILL.md:136` | Do not re-derive or restate the comparative Temporal-vs-LangGraph framework analysis — cross-reference `graph-orchestration-framework-comparison-core` and use its conclusions as given. | `grep-avoid` | P3 |
| S461 | checkpointing-persistence-architecture-core | `SKILL.md:137` | Do not describe checkpointing as merely a performance/efficiency feature when a graph contains non-idempotent nodes — the correctness framing (M1) must be present. | `grep-avoid` | P3 |
| S462 | checkpointing-persistence-architecture-core | `SKILL.md:138` | Do not present the three backend tiers (M4) as a simple linear "better/worse" ranking that ignores the genuine three-way tradeoff structure. | `grep-avoid` | P3 |
| S463 | checkpointing-persistence-architecture-core | `SKILL.md:139` | Do not claim durable execution "is the same as" checkpointing with better marketing — the M5 event-sourcing/replay distinction is a substantive architectural difference, not a labeling difference. | `grep-avoid` | P3 |
| S464 | human-in-the-loop-interrupt-resume-core | `SKILL.md:147` | Do not present the two interrupt granularities (M1) as if one is simply a newer replacement for the other. | `grep-avoid` | advisory |
| S465 | human-in-the-loop-interrupt-resume-core | `SKILL.md:148` | Do not restate `langgraph-core`'s `interrupt_before`/`interrupt_after`/`update_state()`/`as_node` syntax in this skill's own words — cross-reference it instead. | `grep-avoid` | advisory |
| S466 | human-in-the-loop-interrupt-resume-core | `SKILL.md:149` | Do not restate or re-derive checkpointer backend-tier tradeoffs (in-memory vs. networked-DB-class durability, single-process vs. multi-worker read-back safety) — cross-reference `checkpointing-persistence-architecture-core` instead of dupli | `grep-avoid` | advisory |
| S467 | human-in-the-loop-interrupt-resume-core | `SKILL.md:150` | Do not present "pause" as merely a delay mechanism — always account for the state-mutation capability (M2) that makes approval/rejection/modification possible. | `grep-avoid` | advisory |
| S468 | human-in-the-loop-interrupt-resume-core | `SKILL.md:151` | Do not invent specific numeric latency thresholds (e.g., "safe up to 30 seconds") not present in a given scenario — the dependency argument (M4) is about the category of durability required, not a specific number. | `grep-avoid` | advisory |
| S469 | graph-observability-error-handling-core | `SKILL.md:94` | Assuming a checkpointer alone guarantees "resume from last successful node after an unhandled error" — that specific capability is distinct from resuming after a deliberate interrupt (cross-reference `human-in-the-loop-interrupt-resume-core | `advisory` | advisory |
| S470 | graph-observability-error-handling-core | `SKILL.md:115` | Do not present per-node retry configuration as strictly superior to whole-graph failure propagation, or vice versa — M3's tradeoff has genuine costs on both sides, and the correct choice depends on the relative cost of upstream work versus  | `grep-avoid` | P3 |
| S471 | graph-observability-error-handling-core | `SKILL.md:116` | Do not treat a flat execution log as sufficient for graph debugging merely because it was sufficient for a single-agent loop — the M1 derivation is precisely why that assumption fails. | `grep-avoid` | P3 |
| S472 | graph-observability-error-handling-core | `SKILL.md:117` | Do not present LangSmith's trace-tree behavior as verified for frameworks or stacks this domain's research did not directly confirm. | `grep-avoid` | P3 |
| S473 | graph-observability-error-handling-core | `SKILL.md:118` | Do not conflate this skill's graph-level granularity question with Domain 50's single-loop backoff mathematics — they answer different questions at different structural layers (M5). | `grep-avoid` | P3 |
| S474 | graph-observability-error-handling-core | `SKILL.md:119` | Do not assume checkpoint persistence alone implies automatic resume-from-failure-point after an unhandled exception — that is a distinct, not-guaranteed capability (M3). | `grep-avoid` | P3 |
| S475 | graph-observability-error-handling-core | `SKILL.md:120` | Do not re-derive or invent `RetryPolicy` parameter semantics, LangSmith setup steps, or checkpointer API details that belong to `langgraph-core` or `checkpointing-persistence-architecture-core`. | `grep-avoid` | P3 |
| S476 | refactoring-prioritization-core | `SKILL.md:192` | 1. Do NOT present Tornhill hotspot analysis as a proven defect predictor — it is a prioritization heuristic (M1); overclaiming undermines credibility with engineering stakeholders who can find the book's own caveats. | `grep-avoid` | P2 |
| S477 | refactoring-prioritization-core | `SKILL.md:193` | 2. Do NOT multiply raw churn counts by raw LOC/complexity values without normalizing first (M1) — the resulting score's ranking can be distorted by whichever metric happens to span a wider numeric range. | `grep-avoid` | P2 |
| S478 | refactoring-prioritization-core | `SKILL.md:194` | 3. Do NOT rank a refactoring backlog by hotspot score alone — compute RefactorValue (M2) and combine with SQALE TDR (M3) before finalizing priority order. | `grep-avoid` | P2 |
| S479 | refactoring-prioritization-core | `SKILL.md:195` | 4. Do NOT re-derive the SQALE TDR formula in this skill's output — cite `legacy-system-characterization` M1 directly. | `grep-avoid` | P2 |
| S480 | refactoring-prioritization-core | `SKILL.md:196` | 5. Do NOT sequence a multi-module refactor without first constructing the dependency DAG and checking for cycles (M4) — an arbitrary sequence can force redundant rework passes or worse. | `grep-avoid` | P2 |
| S481 | refactoring-prioritization-core | `SKILL.md:197` | 6. Do NOT recommend big-bang refactoring of interdependent modules without first computing the expected-cost comparison against incremental batching (M5). | `grep-avoid` | P2 |
| S482 | refactoring-prioritization-core | `SKILL.md:198` | 7. Do NOT treat a HotspotScore computed months ago as still valid — recompute on the derived cadence (M6) before using it to drive a current sprint's prioritization. | `grep-avoid` | P2 |
| S483 | code-quality-math-foundations-core | `SKILL.md:64` | **IT services delivery SLAs**: India's large offshore/outsourced delivery industry (TCS/Infosys/Wipro/Cognizant-scale engagements) commonly writes defect-density and maintainability-index thresholds directly into master service agreements a | `advisory` | advisory |
| S484 | code-quality-math-foundations-core | `SKILL.md:76` | Unlike M1, Halstead's metrics are not derived from a proven theorem — they are a DEFINED axiomatic construction, built directly from a function's token stream with no reference to control flow. The base counts are: `n1` = number of distinct | `advisory` | advisory |
| S485 | code-quality-math-foundations-core | `SKILL.md:138` | 1. Do NOT present the Maintainability Index (M3) as a mathematically derived formula — it is an empirically-fit regression, and its coefficients are dataset-specific. | `grep-avoid` | P2 |
| S486 | code-quality-math-foundations-core | `SKILL.md:139` | 2. Do NOT treat Cognitive Complexity (M4) as "the new cyclomatic complexity" or a drop-in replacement — they measure different things and diverge sharply on deeply nested, decision-sparse code. | `grep-avoid` | P2 |
| S487 | code-quality-math-foundations-core | `SKILL.md:140` | 3. Do NOT sum raw CC, Cognitive Complexity, and MI values directly (M5) — they are on incompatible scales and MI runs in the opposite direction. | `grep-avoid` | P2 |
| S488 | code-quality-math-foundations-core | `SKILL.md:141` | 4. Do NOT set a hard CI gate on any single metric without pairing it with a human review step (M6) — isolated hard gates invite metric-gaming (e.g. splitting complexity across functions without reducing it). | `grep-avoid` | P2 |
| S489 | code-quality-math-foundations-core | `SKILL.md:142` | 5. Do NOT cite the Halstead Bugs-predicted heuristic (`B=V/3000`, M2) as though it carries the same derivational rigor as Volume's information-theoretic `log2(n)` term. | `grep-avoid` | P2 |
| S490 | code-quality-math-foundations-core | `SKILL.md:143` | 6. Do NOT compute cyclomatic complexity or Cognitive Complexity from a malformed CFG (§1) — missing fallthrough or exception-handler edges silently corrupt both metrics. | `grep-avoid` | P2 |
| S491 | code-quality-math-foundations-core | `SKILL.md:144` | 7. Do NOT re-derive Technical Debt Ratio (SQALE) or Martin's Instability metric here — those belong to `legacy-system-characterization` (Domain 48). | `grep-avoid` | P2 |
| S492 | ai-agents-core | `SKILL.md:60` | Do not use agents for simple tasks that a single prompt or fixed workflow can handle | `grep-avoid` | all |
| S493 | ai-agents-core | `SKILL.md:712` | Do not recommend agent architecture for tasks that a simple prompt or workflow can handle | `grep-avoid` | all |
| S494 | ai-agents-core | `SKILL.md:713` | Do not ignore safety guardrails when designing agent systems | `grep-avoid` | all |
| S495 | ai-agents-core | `SKILL.md:714` | Do not recommend unlimited autonomy without human oversight mechanisms | `grep-avoid` | all |
| S496 | ai-agents-core | `SKILL.md:715` | Do not overlook cost and latency implications of complex agent architectures | `grep-avoid` | all |
| S497 | ai-agents-core | `SKILL.md:716` | Do not build agents without observability and monitoring from day one | `grep-avoid` | all |
| S498 | ai-agents-core | `SKILL.md:717` | Do not assume agents will work correctly without thorough testing and evaluation | `grep-avoid` | all |

*Part B total: 498*

---

## Validation

- Agent rows: **157**
- Skill rows: **498**
- Total: **655**
- Expected: 157 + 498 = 655

Every row carries exactly one enforcement type from the five defined above.
`advisory` rows name no gate for this change; they are carried so the deferred issues
(L1, L2, L3, P1, R1, R2, SEC1) inherit their constraints rather than rediscovering them.
