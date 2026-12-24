"""Policy #2 as documented, driven through the MCP server and the compiled graph.

Both run in child processes with a home folder of their own and only the
variables they need, so nothing calls a network or a model and no credential is
passed on. Typographic characters are assembled at run time.
"""

import asyncio
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

pytestmark = pytest.mark.e2e

_ROOT = Path(__file__).resolve().parents[2]
_FLOW = _ROOT / "scripts" / "3-level-flow.py"
_PASSED_ON = ("SYSTEMROOT", "TEMP", "TMP")
_OPEN, _CLOSE, _APOSTROPHE, _ZWSP = chr(0x201C), chr(0x201D), chr(0x2019), chr(0x200B)
_BOM = bytes((0xEF, 0xBB, 0xBF))
_NOTE = "Typographic quote on a line with an unterminated string: {}:{}"


def _env(home: Path) -> dict:
    """Build the scrubbed environment of a child process.

    Args:
        home: Home folder for the process.

    Returns:
        dict: Environment variables.
    """
    env = {name: os.environ[name] for name in _PASSED_ON if name in os.environ}
    env.update(
        PATH=os.path.dirname(shutil.which("git")),
        HOME=str(home),
        USERPROFILE=str(home),
        SDLC_HOME=str(home),
        PYTHONPATH=os.pathsep.join([str(_ROOT), *filter(None, sys.path)]),
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
    )
    return env


def _call(home: Path, project: Path, *tools: str) -> list:
    """Call server tools on a project, in order, over one stdio session.

    Args:
        home: Home folder for the server process.
        project: Project the tools are pointed at.
        tools: Tool names.

    Returns:
        list: Decoded reply of each tool.
    """
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "sdlc_engine.mcp.servers.sdlc.server"], env=_env(home), cwd=str(home)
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


def _plan(home: Path, library: Path, project: Path) -> subprocess.CompletedProcess:
    """Run a read-only plan through the compiled graph in strict pre-flight mode.

    Args:
        home: Home folder for the process.
        library: Stand-in global library.
        project: Project the pipeline works on.

    Returns:
        subprocess.CompletedProcess: Finished run.
    """
    env = _env(home)
    env.update(CLAUDE_GLOBAL_LIB_PATH=str(library), CLAUDE_HOOK_MODE="0", SDLC_STRICT_PREFLIGHT="1")
    argv = [sys.executable, str(_FLOW), "--invoked-by=plan", "--message=Add a report", f"--project={project}"]
    return subprocess.run(
        argv,
        cwd=project,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=150,
        stdin=subprocess.DEVNULL,
    )


@pytest.fixture
def folders(tmp_path: Path) -> tuple:
    """Create an isolated home folder, a stand-in library and an empty project.

    Args:
        tmp_path: Temporary directory.

    Returns:
        tuple: Home, library and project folders.
    """
    home, library, project = tmp_path / "home", tmp_path / "library", tmp_path / "project"
    for folder in (home, library, project):
        folder.mkdir()
    (library / "ORCHESTRATION_TEMPLATE.md").write_text("# Template\n\nPlan the task.\n", encoding="utf-8")
    (library / "VERSION").write_text("1.0.0\n", encoding="utf-8")
    return home, library, project


def _write(project: Path, files: dict) -> None:
    """Write source files as UTF-8 bytes.

    Args:
        project: Project folder.
        files: Text by file name.
    """
    for name, text in files.items():
        (project / name).write_bytes(text.encode("utf-8"))


def test_closing_quote_warns_and_never_fails_or_rewrites(folders: tuple) -> None:
    """A quote that only closes a string is reported; other quotes are not.

    Args:
        folders: Home, library and project folders.
    """
    home, _, project = folders
    _write(
        project,
        {
            "closing.py": 'a = 1\nb = "text' + _CLOSE + "\n",
            "single.py": "c = 'it" + _APOSTROPHE + "\n",
            "prose.py": 'd = "' + _OPEN + "x" + _CLOSE + _ZWSP + '"  # it' + _APOSTROPHE + "s\n",
            "plain.py": 'e = "no typographic quote, caf' + chr(0xE9) + "\n",
        },
    )
    kept = {path.name: path.read_bytes() for path in project.iterdir()}

    before, fixed = _call(home, project, "check_project", "fix_project")

    entry = before["encoding"]
    assert entry["ok"] is True
    assert sorted(entry["warnings"]) == [_NOTE.format("closing.py", 2), _NOTE.format("single.py", 1)]
    assert fixed["applied"] == []
    assert {path.name: path.read_bytes() for path in project.iterdir()} == kept


def test_only_py_files_fail_the_check(folders: tuple) -> None:
    """An opening quote in code fails a ``.py`` file; ``.pyi`` and ``.pyw`` are skipped.

    Args:
        folders: Home, library and project folders.
    """
    home, _, project = folders
    broken = "a = " + _OPEN + 'text"\n'
    _write(project, {"stub.pyi": broken, "window.pyw": broken})
    assert _call(home, project, "check_project")[0]["encoding"] == {"ok": True}

    _write(project, {"code.py": broken})
    entry = _call(home, project, "check_project")[0]["encoding"]
    assert entry["ok"] is False
    assert entry["files"] == ["code.py"]
    assert "warnings" not in entry


def test_strict_run_continues_on_the_warning_and_stops_on_a_violation(folders: tuple) -> None:
    """In the compiled graph only the violation can stop a strict run.

    Args:
        folders: Home, library and project folders.
    """
    home, library, project = folders
    _write(project, {"closing.py": 'b = "text' + _CLOSE + "\n"})
    subprocess.run(["git", "init", "-q"], cwd=project, check=True)

    done = _plan(home, library, project)
    assert done.returncode == 0, done.stderr[-4000:]
    assert _NOTE.format("closing.py", 1) in done.stderr
    assert "Encoding check failed" not in done.stderr

    (project / "bom.py").write_bytes(_BOM + b"x = 1\n")
    done = _plan(home, library, project)
    assert done.returncode == 1, done.stderr[-4000:]
    assert "Encoding check failed" in done.stderr
