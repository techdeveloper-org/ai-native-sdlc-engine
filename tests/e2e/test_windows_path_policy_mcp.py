"""The Level 0 Windows path policy, driven through the real MCP server over stdio.

The server runs as a child process with a home folder of its own and only the
variables it needs, so nothing calls a network and no credential is passed on.
Paths are assembled at run time so this module does not violate the rule it tests.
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
_BS = chr(92)
_PASSED_ON = ("PATH", "SYSTEMROOT", "TEMP", "TMP")
_WARNING = "Possible path with a backslash eaten by an escape: {}:1"


def _call(home: Path, project: Path, *tools: str) -> list:
    """Call server tools on a project, in order, over one stdio session.

    Args:
        home: Home folder for the server process.
        project: Project the tools are pointed at.
        tools: Tool names.

    Returns:
        list: Decoded reply of each tool.
    """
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
        command=sys.executable, args=["-m", "sdlc_engine.mcp.servers.sdlc.server"], env=env, cwd=str(home)
    )

    async def session_calls() -> list:
        """Open the session and run every call.

        Returns:
            list: Decoded replies.
        """
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                replies = []
                for tool in tools:
                    result = await session.call_tool(tool, {"project_root": str(project)})
                    replies.append(json.loads(result.content[0].text))
                return replies

    return asyncio.run(asyncio.wait_for(session_calls(), 90))


@pytest.fixture
def folders(tmp_path: Path) -> tuple:
    """Create an isolated home folder and an empty project.

    Args:
        tmp_path: Temporary directory.

    Returns:
        tuple: Home folder and project folder.
    """
    home, project = tmp_path / "home", tmp_path / "project"
    home.mkdir()
    project.mkdir()
    return home, project


def test_eaten_escape_fails_on_common_drives_and_only_warns_elsewhere(folders: tuple) -> None:
    """Ordinary strings behind a rare drive letter never fail the check.

    Args:
        folders: Home folder and project folder.
    """
    home, project = folders
    ordinary = {
        "labels.py": "a:\tfirst\nb:\tsecond.txt",
        "readme.py": "Q:\nOpen it\nSee README.md",
        "regex.py": "q:\tmatch " + _BS + "d+",
    }
    for name, value in ordinary.items():
        (project / name).write_text("P = {!r}\n".format(value), encoding="utf-8")

    entry = _call(home, project, "check_project")[0]["windows_path"]
    assert entry["ok"] is True
    assert sorted(entry["warnings"]) == sorted(_WARNING.format(name) for name in ordinary)

    (project / "real.py").write_text("P = {!r}\n".format("C:" + "\new"), encoding="utf-8")
    entry = _call(home, project, "check_project")[0]["windows_path"]
    assert entry["ok"] is False
    assert entry["files"] == ["real.py"]


def test_fix_rewrites_plain_comments_and_leaves_code_and_escapes(folders: tuple) -> None:
    """Only a comment whose backslashes are all separators is changed.

    Args:
        folders: Home folder and project folder.
    """
    home, project = folders
    root = "C:" + _BS + "tmp"
    plain = project / "plain.py"
    escaped = project / "escaped.py"
    code = project / "code.py"
    plain.write_bytes("# see {} for details\n".format(root).encode())
    escaped.write_bytes("# {},sep='{}t'\n".format(root, _BS).encode())
    code.write_bytes("P = r'{}'\n".format(root).encode())
    kept = {path: path.read_bytes() for path in (escaped, code)}

    before, fixed = _call(home, project, "check_project", "fix_project")

    assert before["windows_path"]["files"] == ["code.py", "escaped.py", "plain.py"]
    assert plain.read_bytes() == b"# see C:/tmp for details\n"
    assert {path: path.read_bytes() for path in kept} == kept
    assert fixed["after"]["windows_path"]["files"] == ["code.py", "escaped.py"]
