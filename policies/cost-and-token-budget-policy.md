# LLM Cost, Token Budget and Runaway Loop Policy

**Version:** 2.0.0
**Authority:** `llm-cost-optimizer` (`claude-global-library`)
**Mandatory Skills:** `token-economics-core`, `llm-performance-math-core`, `genai-procurement-decision-core`
**Status:** Guidance, not enforced. This policy blocks nothing.

---

## 1. Summary

The engine does not track money or tokens spent, and it stops no run because of cost.
The figures in section 6 are advice for the person running it. Sections 2 to 5 describe
what the code actually does.

## 2. What is not enforced

| Earlier rule | State |
|---|---|
| $2.00 per task, $10.00 per session, $25.00 global spend caps | Guidance, not enforced |
| Warnings at 80% and 90% of a cap | Do not exist |
| `SDLC_TASK_MAX_BUDGET_USD`, `SDLC_SESSION_MAX_BUDGET_USD` | Read by no code; setting them does nothing |
| Cost circuit breaker (restrict to a cheap model, hard stop) | Does not exist. The engine's circuit breakers react to failing calls, not to spend |
| 15-turn cap on each subagent | Guidance, not enforced |
| Model routing by task complexity | Does not exist. See section 5 |
| `CONVERGENCE_LIMIT_EXCEEDED` file tag | Does not exist. See section 4 |

`TokenBudget` in `sdlc_engine/llm/token_manager.py` is not wired: nothing creates it, and
its step names follow the old pipeline numbering. Its hard error is never raised.

## 3. Where money can be spent

`LLM_PROVIDER` defaults to `auto`. Each call then tries, in this order, every provider
that is configured: `gemini`, `anthropic`, `openai`, `claude_cli`, `ollama`. The first
three are paid APIs and are used before the `claude` CLI, with **no spend cap**.
`LLM_PROVIDER=claude_cli` (with `LLM_FALLBACK` unset) stops the engine calling those APIs
itself. The faithfulness check of the quality gate runs the `claude` CLI directly.

**That setting alone does not keep you off paid billing.** The engine passes its
environment to `claude -p`, and the CLI bills whichever credential it picks. When
`ANTHROPIC_API_KEY` is set (the same variable that turns on the `anthropic` provider),
`claude -p` always uses it instead of your subscription, so every call is billed to the
paid Anthropic API, with no cap
([environment variables](https://code.claude.com/docs/en/env-vars)). To use a
subscription, `ANTHROPIC_API_KEY` must also be unset. Remove `anthropic.api_key` from the
engine's JSON config file too: the command-line entry points copy it into that variable
when the variable is absent. `ANTHROPIC_AUTH_TOKEN`, an `apiKeyHelper` setting, the
Bedrock, Vertex and Foundry variables and a Console login also take the CLI off the
subscription ([authentication](https://code.claude.com/docs/en/authentication)).

USD caps, the price gap between input and output tokens, and prompt-cache discounts
apply only to API billing, which needs billed usage data. The engine records none; the
`claude_cli` provider returns plain text with no usage or cost. If tracking is added
later, it should log estimates (characters divided by 4) and warn only, never block.

The `claude_cli` provider sends the whole prompt on stdin. A large implementation prompt
therefore reaches the model in full. When the system prompt and user message of the
implementation step are the same text, it is sent once.

## 4. Automatic fixing after Step 4

The fixer runs after every Step 4 pass that reports modified files (not in a dry run),
**whether or not `ENABLE_SONARQUBE` is set**.

- It **rewrites your files in place** in the three cases below. Beside each edited file
  it leaves a `.bak`, which holds the text before the last edit only. A warning names
  the changed files.
  - A bare `except:` becomes `except Exception:`.
  - An unused import is deleted only when the line is a whole import of one name, not
    from `__future__`, and no other line of the file mentions that name. "Unused" is
    judged within that file, so an import kept for its side effects or for other modules
    to import (as in `__init__.py`) is deleted too, which can break them.
  - A hard-coded credential is rewritten to read `os.environ.get("NAME", "")` only when
    all of this holds: the line is nothing but `name = "..."` (one plain name, one string
    literal, a whole statement); the name ends in `password`, `passwd`, `secret`,
    `api_key`, `apikey`, `token` or `auth`, in any case; a top-level `import os` stands
    above it; and the file binds `os` in no other way and has no `*` import. The value is
    empty until you set the variable, so code that needs it fails until then, and the old
    secret stays in the `.bak` file and in git history.
- Everything else is reported and never edited, including `eval`, `exec`, TODO comments,
  an import of several names on one line, and any other credential, such as a call
  argument, a password inside a longer string, or a line with a comment or a second
  statement.
- The rest of an edited file is kept byte for byte, including line endings, text
  that is not UTF-8 and a UTF-8 byte order mark. A file that starts with that mark is
  checked and fixed like any other. (The pre-flight check removes the mark at the start of
  a run, so here this concerns a file that gains one during Step 4.)
- It only rescans the files named by its first scan, so it does not go on to edit other
  files in the project.
- **Limit:** at most 2 iterations per Step 4 pass (up to 10 findings each). A failing
  Step 5 review sends the run back to Step 4 up to 3 times, so there are up to 4 passes
  and up to 8 iterations on one file. The limit is not tracked per file.
- A warning lists the files that still have findings, and the outcome is kept in the
  state field `step4_auto_fix_result`.

## 5. Model tiers

Each call site has a fixed tier; task complexity does not change it. Step 4 always asks
for the `deep` tier (Opus on `claude_cli`; each API provider maps the tier to its own
model). Changing this is a product decision.

## 6. Guidance for the person running the engine

- Keep an eye on spend in your provider's console. As a rough yardstick, stop and look
  once a task passes $2 or a session passes $10 of API spend.
- Output tokens usually cost several times more than input tokens, so avoid narrative
  output. Code follows the docstrings-only standard.
- Prompt caching needs a byte-identical prefix. The Step 1 prompt does **not** have one:
  `prompt_gen_expert_caller.py` puts a per-run context block **ahead of** the static
  template. Moving it after the template is a separate change that needs an output
  quality check.
- Use a small model for trivial work when you choose models yourself.
