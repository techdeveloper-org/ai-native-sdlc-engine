# User Preferences Policy (v2.0)

**Status:** Informational. It counts words in session history. Nothing applies the result.

---

## Purpose

Record which skill names, agent names and task-type words turn up in several recent
sessions. It does not learn choices, answer questions or change what the pipeline does.

---

## What Runs

At Level 1 the session loader (`sdlc_engine/context/session_loader.py`) calls
`track_preferences` in `sdlc_engine/context/architecture/preference_tracker.py` on the
pipeline's sessions root and puts the result in the state field `preferences_data`.
The run does not write it to the preferences file.

### What is counted

| Result key | Names looked for |
|------------|------------------|
| `preferred_skills` | the `KNOWN_SKILLS` list in the module |
| `preferred_agents` | the `KNOWN_AGENTS` list in the module |
| `common_task_types` | the keywords in `TASK_TYPE_KEYWORDS`, grouped by task type |

The `preferred_` names are historical: an entry means "mentioned often", not "chosen".

### How it is counted

- A session is one folder in the sessions root with the text files directly in it
  (`.md`, `.txt`, `.json`, `.log`; subfolders are not read), or one such file lying
  directly in the root.
  The current run's folder exists by then, so it is counted too.
- A name counts once per session. It is listed when at least 3 sessions mention it.
  `score` is the share of the scanned sessions that do.
- Matching ignores case and needs whole words: a letter, digit or underscore next to
  a match rejects it, so `latest` is not `test`. A hyphen or other punctuation ends a
  word, so `api-design-core` also counts as `api`. Only the listed forms count:
  `fixed` is not `fix`.
- Negation is not understood: "do not refactor" counts as a `refactor` mention.
- Any mention in those files counts, whoever wrote it.

### Limits

- At most the 25 newest session folders and the 25 newest loose files are read.
- At most 1,000,000 characters of each file are read.
- A line on stderr says when either limit cut something.

---

## What Does Not Happen

- No choice is asked, tracked, learned or applied, and there is nothing to override.
- Nothing is added to the orchestration prompt and no question is auto-answered.
- No preference application is logged.
- There are no technology, language or workflow categories, and no setting for the
  threshold.
- No language, tone or output style is loaded.
- `sdlc_init` copies part of `preferences_data` into the state field
  `user_preferences_context` whenever the data is present, even with every list empty.
  Nothing reads that field. Its `skill_hints` holds the skill list; `model_hint` and
  `complexity_threshold` read keys that are never produced, so they are always `""`
  and `7`.

---

## Command Line

Run from the engine root:

```bash
python -m sdlc_engine.context.architecture.preference_tracker                 # report
python -m sdlc_engine.context.architecture.preference_tracker <sessions_dir>  # other folder
python -m sdlc_engine.context.architecture.preference_tracker --json          # report as JSON
python -m sdlc_engine.context.architecture.preference_tracker --update        # save the report
python -m sdlc_engine.context.architecture.preference_tracker --show-stored   # show the saved one
```

Without a folder argument it reads the pipeline's sessions root
(`~/.claude/memory/logs/sessions` unless the environment moves it).

`--update` replaces `~/.claude/memory/user-preferences.json` with the fresh scan.
Counts are not added to earlier ones, and anything else in that file is lost.
`--show-stored` fills missing keys with empty values and leaves out list entries
that lack a name, count or score.

---

**Version:** 2.0 | **Status:** Informational
