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

## First start

The first start of each version downloads the engine and its dependencies. That can
take longer than the roughly 30 seconds Claude Code waits for a server, and the
tools are then missing from the session. Run this once in a terminal to fill the
cache, then restart Claude Code:

```
uvx --from git+https://github.com/techdeveloper-org/ai-native-sdlc-engine@v2.7.14 python -c pass
```

If the server still times out, raise the limit for the session, in milliseconds:
`MCP_TIMEOUT=120000 claude` (PowerShell: `$env:MCP_TIMEOUT=120000; claude`).

## Tools

| Tool | What it does |
|------|--------------|
| `check_project` | Windows backslash paths and encoding problems; changes nothing |
| `fix_project` | Fixes them, backing up the originals |
| `analyze_project` | Complexity and what depends on the files you will change |
| `find_skills_and_agents` | Searches your skills and agents |

The text-integrity audit of the Unicode policy (mixed line endings, control and bidi
characters) runs only in the pipeline; `check_project` does not report it.

## Your own skills and agents

By default the folders Claude Code reads are searched (`~/.claude` and the
project's `.claude`). To use other folders, create `~/.sdlc/config.json`:

```json
{ "skill_paths": ["~/my-library/skills"], "agent_paths": ["~/my-library/agents"] }
```
