# Context Reading Policy

**VERSION:** 2.0.0
**UPDATED:** 2026-12-25
**TYPE:** Guardrail, advice only
**WHERE:** Level 1, `sdlc_engine/context/context_loader.py`

---

## What this policy is

Read the project's requirements, README and project instructions before changing
its code. This is advice. Nothing checks that it was done and nothing blocks a
write.

The pipeline reads and caches those files, and then drops them. It does **not**
put their content into the orchestration prompt or into a Claude Code session.
Whoever does the work must open the files.

---

## Which files are read

Level 1 looks in the project root only. It does not search parent folders or
subfolders.

| Content | File taken | When there are several matches | Kept |
|---------|------------|--------------------------------|------|
| Requirements | `SRS.md`, else another `SRS.*` | `SRS.md` wins; without it the first by name | first 5,000 characters |
| Overview | `README.md`, else another `README.*` | `README.md` wins; without it the first by name | first 5,000 characters |
| Project instructions | `CLAUDE.md` | - | first 5,000 characters |

The preferred name is looked for in its exact spelling first, then in any case.
A fallback file is read as text whatever its format, so a project with only
`SRS.docx` gets unreadable content.

`CHANGELOG.md`, `VERSION`, `AGENTS.md` and `SYSTEM_REQUIREMENTS_SPECIFICATION.md`
are not read by Level 1.

### A second reader in Step 0

`step0_project_context_node` (`sdlc_engine/nodes/pre_nodes.py`) separately reads
`README.md`, `CHANGELOG.md`, `VERSION`, `pyproject.toml` and `package.json`,
the first 5,120 characters of each, without a cache. Nothing uses its result
either. The two readers have not been merged.

---

## Decoding, size and time limits

- A file is decoded as UTF-8, and a byte order mark is dropped. If it is not
  valid UTF-8, the whole file is decoded as cp1252, and a byte cp1252 does not
  define becomes a replacement character. A file that starts with a UTF-8 byte
  order mark is not read as cp1252: only its invalid bytes are replaced.
- Of a file of 1,000,000 bytes or more only the head is read.
- Reading one file is abandoned after 30 seconds. After 120 seconds in total no
  further file is started.
- A file that cannot be read is skipped with a warning on stderr; the others are
  still loaded and the run goes on.

---

## Deduplication

When at least two files were loaded, a line that an earlier file already has
(order: SRS, README, CLAUDE.md; case and outer spaces ignored) is removed from
the later one. This is done only if it saves at least 20% of the text.

Never removed:

- fenced code blocks, also when the fence opens on a list item line, unless
  the fence is inside a `>` quote;
- lines indented by four spaces or a tab;
- headings that start with `#`, and underlined headings (Markdown `===` or
  `---`, or a reStructuredText punctuation line) together with the lines above
  the underline up to a blank line or a fence. A line starting with three
  backticks is a code fence, never an underline;
- table rows that start with `|`;
- lines shorter than 16 characters;
- repeats inside one file.

Headings and tables written any other way, such as HTML tags or rows without a
leading `|`, are treated as ordinary lines.

---

## Cache

The result is cached per project in `cache/<sha256 of the project path>.json`
under the engine's logs root, for 24 hours. A change of size or modification time
of one of the three chosen files drops the entry. A change to any other file does
not.

---

## What you can see

- stderr lists each loaded file, also when it comes from the cache (marked
  `from cache`). When none is found it says
  `NOTICE: no context files loaded (SRS, README, CLAUDE.md)`.
- In `flow-trace.json`, the `LEVEL_1_CONTEXT` entry has `files_loaded`, for
  example `["SRS", "README", "CLAUDE.md"]`, or `[]`.
- A project with none of the files is not an error. Level 1 still reports OK.

---

## What is not written

`context-raw.json` is not written by a pipeline run. The loader writes it only
when the state has `session_path`, which `FlowState` does not declare, so
LangGraph drops it. Declaring it would also turn on other writes and change which
folder the context monitor measures, so it is left as it is.

---

## Enforcement

None. `hooks/pre_tool_enforcer/policies/context_read.py` is inactive: its hook is
not registered (ADR-006) and nothing writes the flag it waits for.

The `pre-tool-gate` MCP server lives in its own repository and has its own
checks. It is not part of this policy's guarantee.

---

## Tests

`tests/e2e/test_context_reading_policy.py` runs the compiled graph for file
choice, decoding, deduplication, the cache, the stderr list, the notice and the
trace entry.
