# Context Management Policy

**VERSION:** 4.0.0
**UPDATED:** 2026-12-25
**TYPE:** Report only
**WHERE:** Level 1, `sdlc_engine/context/`

---

## What this policy is

Claude Code manages its own context window. The engine does not measure it,
allocate it, compact it, summarize it or block anything because of it.

What the engine does is small: Level 1 reads the heads of the project's SRS,
README and `CLAUDE.md`, may remove lines that repeat between them, and records
which files it read and how many bytes of text that was. **None of this text
reaches a prompt**, so the deduplication has no effect on any model's context.

---

## What happens

1. **Load.** `context_loader.py` takes at most one SRS, one README and
   `CLAUDE.md` from the project root and keeps the first 5,000 characters of
   each. File choice, decoding, limits and cache are described in
   [context-reading-policy.md](context-reading-policy.md).
2. **Deduplicate.** `context_deduplicator.py` runs when at least two files were
   loaded, and removes repeated lines only if that saves at least 20% of the
   text. Code blocks, headings, table rows and short lines stay.
3. **Cache.** The result, deduplicated, is stored per project for 24 hours.
4. **Record.** State keeps `context_files_loaded` (also in `flow-trace.json`)
   and `context_total_bytes`: the UTF-8 size of the text read, which is the
   whole file when it is under 1,000,000 bytes, before the 5,000 character cut.
   It is 0 on a cache hit. It is a size of project files, not of Claude's
   context window.
5. **Drop.** `level1_cleanup` removes the loaded text from the pipeline state.
   This frees Python memory and nothing else.

No context percentage is recorded, in state or in the flow trace.

---

## The standalone monitor

`python sdlc_engine/context/architecture/context_monitor.py [folder] [--json]`
adds up the characters of the `.md`, `.txt`, `.json`, `.log`, `.py`, `.yaml` and
`.yml` files directly inside one folder, divides by four and compares that with a
fixed 180,000. Without a folder it takes the newest folder under the sessions
root (`~/.claude/memory/logs/sessions` by default), never the current directory.

No pipeline node calls it. Its percentage, colour zone and recommendation text
describe the files in that folder, not Claude's context window, and nothing acts
on them.

---

## Not implemented

None of the following exists. An earlier version of this document described them.

- Tracking or projecting token usage during a session, per tool call or on a
  timer.
- Green, yellow, orange and red zones with actions, or any alert.
- Token allocation in tiers, a response reserve, or a budget setting.
- Compaction, summarization, compression or pruning of context.
- Cleanup, archiving or deletion of sessions or caches because of context use.
- The helper scripts, the `scripts/architecture/` and `policies/01-sync-system/`
  paths, and the metrics files of the old document.
- Any hook integration. `hooks/post_tool_tracker/` contains a tool-count
  estimate, but its hook is not registered (ADR-006).
- AST based deduplication. Deduplication compares lines.

Session records written through `session_accumulate` have a `context_pct` field;
the pipeline has no value for it and it stays 0.

The external `mcp-token-optimizer` server is a separate project. This policy does
not rely on it and the `sdlc-tools` plugin does not register it.

---

## Tests

`tests/e2e/test_context_management_policy.py`
