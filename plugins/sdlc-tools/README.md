# sdlc-tools

LLM-free tools for a Claude Code session. Your session does the thinking; no API
key is needed and no other model is called.

## Requirements

[uv](https://docs.astral.sh/uv/) on your PATH. It fetches and runs the server.

## Install

```
/plugin marketplace add techdeveloper-org/ai-native-sdlc-engine
/plugin install sdlc-tools@techdeveloper-org
```

The server starts whenever the plugin is enabled.

## Tools

| Tool | What it does |
|------|--------------|
| `check_project` | Windows backslash paths and encoding problems; changes nothing |
| `fix_project` | Fixes them, backing up the originals |
| `analyze_project` | Complexity and what depends on the files you will change |
| `find_skills_and_agents` | Searches your skills and agents |

## Your own skills and agents

By default the folders Claude Code reads are searched (`~/.claude` and the
project's `.claude`). To use other folders, create `~/.sdlc/config.json`:

```json
{ "skill_paths": ["~/my-library/skills"], "agent_paths": ["~/my-library/agents"] }
```
