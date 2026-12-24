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
_LIMIT = "on the line Python reports"
_MERGE_KEYS_SCRIPT = """
import json, sys
from sdlc_engine.pipeline.orchestrator import create_flow_graph, create_initial_state

state = create_initial_state(project_root=sys.argv[1], user_message="x")
config = {"configurable": {"thread_id": "merge-keys"}}
for chunk in create_flow_graph(hook_mode=True).stream(state, config, stream_mode="updates"):
    if "preflight_guard_merge" in chunk:
        print("MERGE_KEYS " + json.dumps(sorted(chunk["preflight_guard_merge"])))
        break
"""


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


def _plan(home: Path, library: Path, project: Path, strict: str = "1") -> subprocess.CompletedProcess:
    """Run a read-only plan through the compiled graph.

    Args:
        home: Home folder for the process.
        library: Stand-in global library.
        project: Project the pipeline works on.
        strict: Value of ``SDLC_STRICT_PREFLIGHT``.

    Returns:
        subprocess.CompletedProcess: Finished run.
    """
    env = _env(home)
    env.update(CLAUDE_GLOBAL_LIB_PATH=str(library), CLAUDE_HOOK_MODE="0", SDLC_STRICT_PREFLIGHT=strict)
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


def _line_with(path: str, marker: str) -> str:
    """Return the one line of a repository document that holds a marker.

    Args:
        path: Document, relative to the repository root.
        marker: Text that identifies the line.

    Returns:
        str: The line.
    """
    found = [line for line in (_ROOT / path).read_text(encoding="utf-8").splitlines() if marker in line]
    assert len(found) == 1, found
    return found[0]


def test_only_the_reported_line_is_inspected_and_the_documents_say_so(folders: tuple) -> None:
    """A quote below the line Python reports gives no warning, as documented.

    Args:
        folders: Home, library and project folders.
    """
    home, _, project = folders
    _write(
        project,
        {
            "triple.py": 'a = """first\nsecond' + _CLOSE + '""\n',
            "docstring.py": 'def f():\n    """Summary.\n\n    ' + _CLOSE * 3 + "\n",
            "continued.py": 'b = "first \\\nsecond' + _CLOSE + "\n",
        },
    )
    assert _call(home, project, "check_project")[0]["encoding"] == {"ok": True}

    _write(project, {"opening.py": 'c = """it' + _APOSTROPHE + "s\nnever closed\n"})
    entry = _call(home, project, "check_project")[0]["encoding"]
    assert entry["ok"] is True
    assert entry["warnings"] == [_NOTE.format("opening.py", 1)]

    assert _LIMIT in _line_with("README.md", "gets a warning with file and line")
    assert _LIMIT in _line_with("CHANGELOG.md", "only closes a straight-quoted string")


def test_an_unfixable_finding_stops_only_a_strict_run_and_the_readme_says_so(folders: tuple) -> None:
    """A non-UTF-8 file is reported by default and stops the run only when strict.

    Args:
        folders: Home, library and project folders.
    """
    home, library, project = folders
    (project / "legacy.py").write_bytes(b"x = 'caf" + bytes((0xE9,)) + b"'\n")
    subprocess.run(["git", "init", "-q"], cwd=project, check=True)

    done = _plan(home, library, project, strict="0")
    assert done.returncode == 0, done.stderr[-4000:]
    assert "Encoding check failed" in done.stderr

    done = _plan(home, library, project)
    assert done.returncode == 1, done.stderr[-4000:]

    assert "reported" in _line_with("README.md", "| **Stage 0 (Level 0)** |")
    assert "or the findings reported" in _line_with("README.md", "Environment verified")


def test_policy_names_every_key_the_merge_node_sets(folders: tuple) -> None:
    """The compiled graph's merge node sets only keys the policy lists.

    Args:
        folders: Home, library and project folders.
    """
    home, _, project = folders
    (project / "legacy.py").write_bytes(b"x = '" + bytes((0xE9,)) + b"'\n")
    done = subprocess.run(
        [sys.executable, "-c", _MERGE_KEYS_SCRIPT, str(project)],
        cwd=home,
        env=_env(home),
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=150,
        stdin=subprocess.DEVNULL,
    )
    marked = [line for line in done.stdout.splitlines() if line.startswith("MERGE_KEYS ")]
    assert marked, done.stderr[-4000:]
    keys = json.loads(marked[0].split(" ", 1)[1])

    bullet = _line_with("policies/encoding-validation-policy.md", "**State Synchronization:**")
    described = bullet.split("`preflight_guard_merge_node`", 1)[1]
    assert [key for key in keys if f"`{key}`" not in described] == []
    assert "encoding_check" not in keys
