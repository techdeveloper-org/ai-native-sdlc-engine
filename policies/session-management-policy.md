# Session Management Policy

**Version:** 3.1.0
**Status:** ACTIVE
**Last Updated:** 2026-12-25
**Supersedes:** `session-chaining-policy.md`, `session-memory-policy.md`, `session-pruning-policy.md` (1,876 lines combined)
**Design record:** the architecture this policy governs is specified in the session-management remediation blueprint (ADR). This document states the *rules*; the blueprint states the *design*.

---

## 0. Why this document replaced three others

The three superseded policies described a system that was never built. Between them they named
fourteen scripts — `session-loader.py`, `session-search.py`, `auto-save-session.py`,
`session-auto-save-daemon.py`, `session-pruning-daemon.py`, `archive-old-sessions.py`,
`session-start.sh`, `session-chain-manager.py`, `clear-session-handler.py` and others. None of them
existed on disk. The real implementation was a different shape entirely: an MCP server and a
LangGraph node.

Because the spec and the code never described the same system, drift between them was undetectable
by construction. Every defect found in the 2026-08 audit was downstream of that.

This policy is therefore written to be **falsifiable**: §7 names real module paths and marks each
one's status, so a reader can check the claim rather than trust it. Section 4's invariant **I6**
makes keeping that section honest a rule rather than a courtesy.

---

## 1. Purpose

Session management records what each run does under a session ID and links the runs of one project.
It is the state-persistence layer beneath the workflow engine, not a part of it.

It does **not** restore anything into a new run. Section 4 (I1) and section 6 say what is missing.

---

## 2. Scope — what session management owns

| Concern | Description | State |
|---|---|---|
| **Identity** | Resolving and publishing the session ID | Implemented, with the limit in I2 |
| **Chaining** | Parent/child links, related-session links, tags, and the index over them | Parent links and tags are automatic; related links are manual |
| **Accumulation** | Per-request records: prompt, task type, skill, model, complexity, cwd | Implemented, with the limit in I3 |
| **Summary** | A human-readable record of a session | Manual (`session_finalize`) |
| **Project memory** | A cumulative per-project summary | **Not implemented** |
| **Retention** | Pruning and archival of old sessions | **Not working for session folders** (section 8) |

---

## 3. Out of scope

Session management **must never import or call** git, GitHub, PR, Jira, or any other SDLC
integration. Those are Level 2 pipeline steps and own their own lifecycles.

This is a hard architectural boundary, not a style preference. The superseded
`session-memory-policy.md` carried an entire `Git Auto-Commit Integration` section that ran
`git add -A` / `commit` / `push` from the session layer, and a session schema with
`repos_committed` and `commit_hashes` fields. That coupling is removed and must not return.

**The one permitted direction — inbound, opaque, one-way.** The SDLC layer MAY write metadata
*into* the session store: `issue_id`, `agent_id`, failure reasons, and similar references. The
session layer stores and returns these values without interpreting them and without any dependency
on the layer that produced them. This is what allows the question *"which agent failed in which
session?"* to be answered without coupling.

Also out of scope: the LangGraph graph topology, and re-registering the hooks that ADR-017
unregistered.

---

## 4. Invariants

A change that makes one of these worse is a defect. Where the code does not yet meet one, the text
says so instead of promising it.

**I1 — Restore before anything else. NOT IMPLEMENTED.**
The session node is the first substantive node after the Level 0 pre-flight guard, but it restores
nothing: no chain context and no project summary reach a new run. `session_get_context` can read the
chain, but only when someone calls it. No downstream node may assume restored context.

**I2 — Identity is keyed to Claude Code's own session UUID.**
The ID is taken from the first of: `--session-id=`, a hook event on stdin, `CLAUDE_SESSION_ID`, the
pointer file, the legacy progress file, and only then a new synthetic one. A supplied UUID is stored whole, as
`SESSION-<uuid>`. An ID the engine mints (`SESSION-<date>-<time>-<suffix>`) is **marked**:
`session.json` carries `"synthetic": true` in its metadata. A UUID is never truncated into an ID.

**Known limit:** the pointer file is global. A run that is given no ID takes over the last one, even
from another project or conversation, so IDs are **not unique per run or per terminal**. Pass
`--session-id=<id>` (the plugin entry point takes `--session-id <id>`) to keep runs apart. Changing
this is a code change awaiting the owner's approval.

**I3 — Every write goes through the locked entry point. NOT MET by the in-engine store.**
The hooks use `locked_json_update`, and the standalone server uses a locked `modify()`. The
in-engine store (`sdlc_engine/mcp/session_mcp_server.py`, which the pipeline imports) reads and then
writes without a lock. **Concurrent runs can lose chain and accumulator records, including writes
that reported success.** Do not treat those records as complete.

**I4 — Finalize is manual.**
Nothing calls finalize by itself: not the pipeline's terminal node and not the Stop hook. A summary
is written only when `session_finalize` is called. Running it again rewrites the summary.

**I5 — The session layer never depends on the SDLC layer.** See §3.

**I6 — Spec and implementation must name each other.**
Any module implementing this policy is listed in §7 with its status. Any module listed in §7 must
exist at the stated path, or be explicitly marked as planned with the phase that delivers it.
Naming a component that does not exist is the specific failure that made the superseded policies
worthless.

---

## 5. Data model

Where session state is written today. It is **split over several trees**; a reader has to know which
one it wants. `{home}` is `SDLC_HOME`, else `CLAUDE_HOME`, else `~/.sdlc` or `~/.claude`.
`{memory}` is `CLAUDE_HOME/memory`, else `~/.claude/memory` (an IDE data or install directory
overrides it) and **ignores `SDLC_HOME`**. `{config}` is `{home}/memory/config` once `{home}/memory`
exists and `{home}/data/config` before that, so it can move after the first run (a data-directory
variable overrides it). The standalone server resolves its own `{config}` and ignores `SDLC_HOME`.

| Artifact | Location | Written by |
|---|---|---|
| Session folder, `session.json` | `{memory}/logs/sessions/{session_id}/` | Level 1 node |
| Session pointer | `{memory}/.current-session.json` | hooks and pipeline (the MCP server keeps its own in `{config}`) |
| Last session per project | `{memory}/logs/.last-session-by-project.json` | Level 1 node |
| Chain index | `{config}/.chain-index.json` | session store |
| Accumulator and summary | `{config}/logs/sessions/{session_id}/session-summary.json` and `.md` | session store |
| Audit, decision and error logs | `{home}/logs/sessions/{session_id}/` | pipeline |
| Checkpoints | `{home}/logs/{session_id}/checkpoints/` | pipeline |

There is no project summary, no SQLite session ledger and no memory partition. Existing folders stay
where they are; joining the trees needs a migration the owner has to approve.

The chain index is the only copy of the links and tags. Nothing rebuilds it from the session folders.

---

## 6. Lifecycle

```
IDENTIFY    session ID                                       (I2)
   |
CHAIN       link a new session to the project's previous one
   |
ACCUMULATE  one record when a run reaches its output node    (I3 limit)
   |
FINALIZE    manual: session_finalize                         (I4)
```

RESTORE, project-summary update and automatic FINALIZE are **not implemented**.

Chaining works across processes: the Level 1 node reads the project's last session ID from disk and
replaces it under a lock. A session is linked only on its first run. A run that reuses an ID (I2)
adds no link, and a `--dry-run` records its session like any other run.

---

## 7. Component map

Per invariant **I6**, this section is the falsifiable claim. Status is as of 2026-12-25.

| Component | Path | Status |
|---|---|---|
| Session identity resolution | `hooks/session_context.py` | **Working**, with the limit in I2; also provides `FileLock`, `atomic_write_text`, `locked_json_update` |
| Level 1 session node | `sdlc_engine/context/session_loader.py` | **Partial** — creates, marks and chains the session; restores nothing (I1) |
| Direct-import bridge | `sdlc_engine/mcp/session_hooks.py` | **Working** — used to link, tag and accumulate; its finalize function has no caller |
| In-engine session store and server | `sdlc_engine/mcp/session_mcp_server.py` | **Live** for the pipeline's own writes; unlocked (I3). Also starts as a stdio server |
| Standalone MCP server | `mcp-session-mgr` (separate repo) | Optional. `plugin/mcp-registry.json` does **not** list it, so register it by hand |
| Pruning | `sdlc_engine/context/architecture/session_pruner.py` | **Runs, archives no session folders** (section 8) |

**Two implementations exist.** The engine imports its own copy in process; an MCP client reaches
whichever server it registered. They share a file layout, not locking.

**The repository generator.** `scripts/tools/create_mcp_repos.py` creates missing repositories. It
skips an existing one unless `--force` is given, and never writes to `mcp-session-mgr`. With
`--force` it overwrites `server.py` and `base/` of the others.

---

## 8. Retention

Nothing archives session folders.

- The pruner runs at Level 1 (also under `--dry-run`) but collects only **files** named `session-*`
  or `session_*`. Sessions are folders, so their folders are never archived or deleted.
- `session_archive` only moves `session-*.md` files under `{config}/sessions/{project}/`.

This is kept on purpose: a change would start moving user session data and needs a dry-run first and
the owner's approval.

---

## 9. Governance

This file is the single source of truth for session-management policy. It lives in the repository
so that policy and code change together and in one place.

The three superseded policies previously existed in two locations — this repository and
`~/.claude/policies/01-sync-system/session-management/` — with no synchronisation between them.
The unversioned copies are retired **only after this document is committed**.

Changes to session-management behaviour update this file in the same change as the code. A
component named here that does not exist, or a component that exists and is not named here,
violates **I6** and is a defect in this document. `tests/e2e/test_session_management_policy.py`
checks chaining, the synthetic mark, ID reuse, manual finalize and server start-up.
