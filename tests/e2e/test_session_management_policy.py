"""E2E tests for policy #7: session identity, chaining, synthetic marking and finalize.

Graph tests run the real compiled graph up to the session node, one process per
run, with a throwaway home and no key. The MCP tests start the in-engine server
as a script and talk to it over stdio.
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.e2e

_ROOT = Path(__file__).resolve().parents[2]
_SERVER = _ROOT / "sdlc_engine" / "mcp" / "session_mcp_server.py"
_PASSED_ON = ("SYSTEMROOT", "TEMP", "TMP")
_CLAUDE_UUID = "11111111-2222-3333-4444-555555555555"
_GRAPH_SCRIPT = """
import json, sys
from pathlib import Path
from sdlc_engine.pipeline.orchestrator import create_flow_graph, create_initial_state

state = create_initial_state(session_id=sys.argv[2], project_root=sys.argv[1], user_message="x")
config = {"configurable": {"thread_id": "session-management-policy"}}
report = {}
for chunk in create_flow_graph(hook_mode=True).stream(state, config, stream_mode="updates"):
    if "level1_session" in chunk:
        report = chunk["level1_session"]
        break

from sdlc_engine.context.helpers import _LEVEL1_SESSION_LOGS_DIR
from sdlc_engine.mcp.session_mcp_server import CHAIN_INDEX_FILE

meta = json.loads((_LEVEL1_SESSION_LOGS_DIR / report["session_id"] / "session.json").read_text(encoding="utf-8"))["metadata"]
index = json.loads(CHAIN_INDEX_FILE.read_text(encoding="utf-8")) if CHAIN_INDEX_FILE.exists() else {}
chain = index.get("sessions", {}).get(report["session_id"], {})
print("REPORT " + json.dumps({"id": report["session_id"], "meta": meta, "parent": chain.get("parent")}))
"""


def _env(home: Path, python_path: list) -> dict:
    """Build a scrubbed environment whose home folders point at a throwaway one.

    Args:
        home: Throwaway home, also used as SDLC_HOME. Its memory folder is
            created so that the config directory does not move between runs.
        python_path: Entries for PYTHONPATH.

    Returns:
        dict: The environment.
    """
    (home / "memory").mkdir(parents=True, exist_ok=True)
    env = {name: os.environ[name] for name in _PASSED_ON if name in os.environ}
    env.update(
        PATH=os.path.dirname(shutil.which("git")),
        HOME=str(home),
        USERPROFILE=str(home),
        SDLC_HOME=str(home),
        PYTHONPATH=os.pathsep.join(python_path),
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
    )
    return env


def _project(tmp_path: Path, name: str) -> Path:
    """Create an empty git project with no remote.

    Args:
        tmp_path: Temporary directory.
        name: Folder name.

    Returns:
        Path: The project folder.
    """
    project = tmp_path / name
    project.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=project, check=True)
    return project


def _graph(tmp_path: Path, project: Path, session_id: str = "") -> dict:
    """Run the compiled graph through the session node in a new process.

    Args:
        tmp_path: Temporary directory holding the home, which stays between calls.
        project: Project folder.
        session_id: Session ID to pass in, or "" to pass none.

    Returns:
        dict: The session ID, the session.json metadata and the chain parent.
    """
    done = subprocess.run(
        [sys.executable, "-c", _GRAPH_SCRIPT, str(project), session_id],
        cwd=_ROOT,
        env=_env(tmp_path / "home", [str(_ROOT), *filter(None, sys.path)]),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=150,
        stdin=subprocess.DEVNULL,
    )
    marked = [line for line in done.stdout.splitlines() if line.startswith("REPORT ")]
    assert marked, done.stderr[-4000:]
    report = json.loads(marked[0].split(" ", 1)[1])
    state_files = {str(p.relative_to(tmp_path)): p.read_text("utf-8") for p in (tmp_path / "home").rglob(".*.json")}
    report["debug"] = [ln[:300] for ln in done.stderr.splitlines() if "chain" in ln.lower() or "session_load" in ln.lower()]
    report["files"] = state_files
    return report


def test_runs_of_one_project_chain_across_processes(tmp_path: Path) -> None:
    """A new session links to the project's previous one, and only to that one."""
    first_project = _project(tmp_path, "one")
    other_project = _project(tmp_path, "two")

    first = _graph(tmp_path, first_project, "SESSION-a")
    other = _graph(tmp_path, other_project, "SESSION-b")
    second = _graph(tmp_path, first_project, "SESSION-c")
    resumed = _graph(tmp_path, first_project, "SESSION-a")

    assert first["parent"] is None
    assert other["parent"] is None
    for key, value in {**second["files"], "debug": second["debug"]}.items():
        print("DIAG", key, value)
    assert second["parent"] == "SESSION-a"
    assert resumed["parent"] is None


def test_minted_id_is_marked_synthetic_and_reused_without_an_id(tmp_path: Path) -> None:
    """A minted ID says so; a later run given no ID takes it over, as the policy warns."""
    minted = _graph(tmp_path, _project(tmp_path, "one"))
    reused = _graph(tmp_path, _project(tmp_path, "two"))

    assert minted["meta"]["synthetic"] is True
    assert reused["id"] == minted["id"]
    assert reused["meta"]["synthetic"] is True


def test_claude_uuid_is_kept_whole_and_not_marked(tmp_path: Path) -> None:
    """A supplied Claude session UUID is stored verbatim with no synthetic mark."""
    report = _graph(tmp_path, _project(tmp_path, "one"), _CLAUDE_UUID)

    assert report["id"] == "SESSION-" + _CLAUDE_UUID
    assert "synthetic" not in report["meta"]


def _call_tools(home: Path, calls: list) -> list:
    """Start the server as a script and call tools on it over stdio.

    The repository is left out of PYTHONPATH so the script has to find the
    engine package by itself.

    Args:
        home: Throwaway home.
        calls: Pairs of tool name and arguments, called in order.

    Returns:
        list: One pair per call of the parsed result and the summary files that
        exist after it.
    """
    mcp = pytest.importorskip("mcp")
    from mcp.client.stdio import stdio_client

    others = [p for p in sys.path if p and not Path(p).resolve().is_relative_to(_ROOT)]
    params = mcp.StdioServerParameters(
        command=sys.executable, args=[str(_SERVER)], env=_env(home, others), cwd=str(home)
    )

    async def _run() -> list:
        async with stdio_client(params) as (read, write):
            async with mcp.ClientSession(read, write) as session:
                await session.initialize()
                seen = []
                for name, arguments in calls:
                    result = await session.call_tool(name, arguments)
                    seen.append((json.loads(result.content[0].text), list(home.rglob("session-summary.md"))))
                return seen

    return asyncio.run(asyncio.wait_for(_run(), timeout=90))


def test_server_script_starts_and_finalize_is_manual(tmp_path: Path) -> None:
    """No summary exists until session_finalize is called for a session with records."""
    sid = "SESSION-" + _CLAUDE_UUID

    accumulated, unknown, finalized = _call_tools(
        tmp_path / "home",
        [
            ("session_accumulate", {"session_id": sid, "prompt": "p"}),
            ("session_finalize", {"session_id": "SESSION-nothing"}),
            ("session_finalize", {"session_id": sid}),
        ],
    )

    assert accumulated[0]["success"] is True
    assert accumulated[1] == []
    assert unknown[0]["success"] is False
    assert unknown[1] == []
    assert finalized[0]["success"] is True
    assert [path.parent.name for path in finalized[1]] == [sid]
