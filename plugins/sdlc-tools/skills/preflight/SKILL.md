---
name: preflight
description: Use before starting a coding task in a project, or when the user asks to check or fix Windows paths or file encoding, or to see what a change could break.
---

# Pre-flight

Use the `sdlc` MCP tools, passing the project's absolute path.

1. `check_project`. If both checks are ok and neither lists `warnings`, say so in one line and continue. Show any `warnings` to the person; they never fail a check and are not auto-fixed.
2. If not, list the files. `fix_project` rewrites them (originals are backed up),
   so ask before calling it unless the user already asked for a fix.
3. Report anything still failing under `after`; those need a manual edit.
4. Before editing existing code, call `analyze_project` with the files you plan
   to change and mention callers that could break.
5. Call `find_skills_and_agents` with a few words about the task, and read the
   files of the matches that apply.
