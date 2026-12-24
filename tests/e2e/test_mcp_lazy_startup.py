"""The sdlc MCP server starts without the pipeline, driven over stdio (#377).

The real server runs as a child process under ``-X importtime``, so its stderr
names every module it imports and when. No timing is asserted: what made the
start slow was what got imported.
"""

import asyncio
import json
import os
import sys
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

pytestmark = pytest.mark.e2e

_ROOT = Path(__file__).resolve().parents[2]
_PASSED_ON = ("PATH", "SYSTEMROOT", "TEMP", "TMP")
_HEAVY = ("sdlc_engine.pipeline", "sdlc_engine.llm.llm_call", "sdlc_engine.nodes", "langgraph", "anthropic")
_FIRST_USE = (
    "sdlc_engine.security.preflight_nodes",
    "sdlc_engine.security.preflight_recovery",
    "sdlc_engine.analysis.call_graph_analyzer",
    "sdlc_engine.analysis.complexity_calculator",
)


def _imported(log: Path) -> set:
    """Read the module names the server has imported so far.

    Args:
        log: File holding the server's stderr.

    Returns:
        set: Module names from the ``-X importtime`` lines.
    """
    lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
    return {line.rsplit("|", 1)[-1].strip() for line in lines if line.startswith("import time:")}


def _heavy(modules: set) -> list:
    """Pick out pipeline, LLM and graph modules.

    Args:
        modules: Imported module names.

    Returns:
        list: The ones the server has no use for.
    """
    return sorted(name for name in modules if any(name == h or name.startswith(h + ".") for h in _HEAVY))


def test_server_loads_tool_code_on_first_use_and_never_the_pipeline(tmp_path: Path) -> None:
    """Tool modules arrive with the first call; the pipeline and LLM code never do.

    Args:
        tmp_path: Temporary directory.
    """
    home, project, log = tmp_path / "home", tmp_path / "project", tmp_path / "server.err"
    home.mkdir()
    project.mkdir()
    (project / "m.py").write_text("def one() -> int:\n    return 1\n", encoding="utf-8")
    env = {name: os.environ[name] for name in _PASSED_ON if name in os.environ}
    env.update(
        HOME=str(home),
        USERPROFILE=str(home),
        SDLC_HOME=str(home),
        PYTHONPATH=os.pathsep.join([str(_ROOT), *filter(None, sys.path)]),
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
    )
    params = StdioServerParameters(
        command=sys.executable,
        args=["-X", "importtime", "-m", "sdlc_engine.mcp.servers.sdlc.server"],
        env=env,
        cwd=str(home),
    )
    calls = [
        ("check_project", {}),
        ("fix_project", {}),
        ("analyze_project", {"files": ["m.py"]}),
        ("find_skills_and_agents", {"query": "testing"}),
    ]

    async def session_calls() -> set:
        """Open the session and call all four tools.

        Returns:
            set: Modules imported by the end of the handshake.
        """
        with log.open("w", encoding="utf-8") as errlog:
            async with stdio_client(params, errlog=errlog) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    at_start = _imported(log)
                    for tool, arguments in calls:
                        result = await session.call_tool(tool, {"project_root": str(project), **arguments})
                        assert isinstance(json.loads(result.content[0].text), dict), tool
                    return at_start

    at_start = asyncio.run(asyncio.wait_for(session_calls(), 90))
    at_end = _imported(log)

    assert "sdlc_engine.mcp.servers.sdlc.catalog" in at_start
    assert not at_start.intersection(_FIRST_USE)
    assert at_end.issuperset(_FIRST_USE)
    assert _heavy(at_start) == []
    assert _heavy(at_end) == []
