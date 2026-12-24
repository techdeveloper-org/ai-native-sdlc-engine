"""Policy #3 as documented, driven through the compiled graph, the CLI and the MCP server.

Everything runs in child processes with a home folder of their own and only the
variables they need, so nothing calls a network or a model and no credential is
passed on. Non-ASCII characters are assembled at run time.
"""

import asyncio
import json
import os
import re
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
_POLICY = "policies/unicode-fix-policy.md"
_PASSED_ON = ("SYSTEMROOT", "TEMP", "TMP")
_CANDRABINDU, _BIDI, _ZWSP, _LOSSY = chr(0x0901), chr(0x202E), chr(0x200B), chr(0xFFFD)
_ANALYZER = _ROOT / "sdlc_engine" / "nodes" / "architecture" / "01-task-breakdown" / "task_auto_analyzer.py"
_OWN_SETUP = re.compile(
    r"reconfigure\(\s*encoding|TextIOWrapper\(\s*sys\.|codecs\.(getwriter|getreader|StreamWriter|StreamReaderWriter)"
    r"|sys\.std(in|out|err)\s*=[^=]"
)
_PREFIX = "[LEVEL 0] "
_WARNED = "(warning only)"
_GRAPH_SCRIPT = """
import json, sys
from sdlc_engine.pipeline.orchestrator import create_flow_graph, create_initial_state

state = create_initial_state(project_root=sys.argv[1], user_message="x")
config = {"configurable": {"thread_id": "unicode-policy"}}
seen = {}
for chunk in create_flow_graph(hook_mode=True).stream(state, config, stream_mode="updates"):
    for node, update in chunk.items():
        seen.setdefault(node, update or {})
    if "level1_session" in chunk:
        break
unicode_update = seen["preflight_guard_unicode"]
report = {key: value for key, value in unicode_update.items() if key.startswith("unicode_")}
report["choice"] = seen.get("ask_preflight_guard_fix", {}).get("preflight_user_choice")
print("REPORT " + json.dumps(report))
"""
_BROKEN_STDIN_SCRIPT = """
import io, os, runpy, sys


class Broken(io.TextIOWrapper):
    def reconfigure(self, **kwargs):
        raise RuntimeError("stream refuses")


sys.stdin = Broken(sys.stdin.buffer, encoding="cp1252")
sys.argv = sys.argv[1:]
sys.path.insert(0, os.path.dirname(sys.argv[0]))
runpy.run_path(sys.argv[0], run_name="__main__")
"""


_STREAMS_SCRIPT = """
import runpy, sys

try:
    runpy.run_path(sys.argv.pop(1), run_name=sys.argv.pop(1))
except SystemExit:
    pass
for stream in (sys.stdout, sys.stderr):
    sys.__stderr__.write("STREAM %s %s\\n" % (stream.encoding, stream.errors))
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
    subprocess.run(["git", "init", "-q"], cwd=project, check=True)
    return home, library, project


def _graph(home: Path, project: Path) -> tuple:
    """Run the compiled graph up to Level 1.

    Args:
        home: Home folder for the process.
        project: Project the pipeline checks.

    Returns:
        tuple: The unicode node's report and the text the run wrote to stderr.
    """
    done = subprocess.run(
        [sys.executable, "-c", _GRAPH_SCRIPT, str(project)],
        cwd=home,
        env=_env(home),
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=150,
        stdin=subprocess.DEVNULL,
    )
    marked = [line for line in done.stdout.splitlines() if line.startswith("REPORT ")]
    assert marked, done.stderr[-4000:]
    return json.loads(marked[0].split(" ", 1)[1]), done.stderr


def _piped(folders: tuple, payload: bytes, *prefix: str) -> str:
    """Pipe bytes to a read-only plan run whose streams default to cp1252.

    Args:
        folders: Home, library and project folders.
        payload: Bytes written to stdin.
        prefix: Interpreter arguments placed before the flow script.

    Returns:
        str: Everything the run wrote to stderr.
    """
    home, library, project = folders
    env = _env(home)
    env.update(CLAUDE_GLOBAL_LIB_PATH=str(library), CLAUDE_HOOK_MODE="0", PYTHONUTF8="0", PYTHONIOENCODING="cp1252")
    argv = [sys.executable, *prefix, str(_FLOW), "--invoked-by=plan", "--summary", f"--project={project}"]
    done = subprocess.run(argv, cwd=project, env=env, input=payload, capture_output=True, timeout=150)
    return done.stderr.decode("utf-8", errors="replace")


def _policy_text() -> str:
    """Return the policy with line breaks folded, so a sentence can be searched.

    Returns:
        str: Policy text on one line.
    """
    return " ".join((_ROOT / _POLICY).read_text(encoding="utf-8").split())


def test_findings_warn_once_per_category_and_leave_the_check_passing(folders: tuple) -> None:
    """Each recorded category prints a counted warning; ``unicode_check`` stays True.

    Args:
        folders: Home, library and project folders.
    """
    home, _, project = folders
    for index in range(7):
        (project / f"mixed{index}.py").write_bytes(b"a = 1\r\nb = 2\n")
    (project / "control.py").write_bytes(b"# " + bytes((1,)) + b"\n")
    (project / "bidi.py").write_bytes(("# " + _BIDI + "\n").encode("utf-8"))
    (project / "lossy.py").write_bytes(("x = '" + _LOSSY + "'\n").encode("utf-8"))

    report, stderr = _graph(home, project)

    assert report["unicode_check"] is True
    warned = [line for line in stderr.splitlines() if line.startswith(_PREFIX) and _WARNED in line]
    first_five = ", ".join(f"mixed{index}.py" for index in range(5))
    assert sorted(warned) == [
        _PREFIX + "Bidirectional control characters (warning only) in 1 file(s): bidi.py",
        _PREFIX + "Control characters (warning only) in 1 file(s): control.py",
        _PREFIX + f"Mixed line endings (warning only) in 7 file(s): {first_five} (and 2 more)",
        _PREFIX + "Replacement characters (warning only) in 1 file(s): lossy.py",
    ]


def test_zero_width_and_clean_files_print_nothing_and_no_step_log_is_written(folders: tuple) -> None:
    """Zero-width characters are not recorded, and the policy says so.

    Args:
        folders: Home, library and project folders.
    """
    home, _, project = folders
    (project / "zero.py").write_bytes(("x = '" + _ZWSP + "'\n").encode("utf-8"))

    report, stderr = _graph(home, project)

    assert _WARNED not in stderr
    assert [report[key] for key in sorted(report) if key.endswith(("_files", "_endings", "_substitutions"))] == [
        [],
        [],
        [],
        [],
    ]
    assert list(home.rglob("level-minus1-logs")) == list(project.rglob("level-minus1-logs")) == []
    assert "Zero-width characters are detected by the scanner but are not recorded" in _policy_text()
    assert "A pipeline run writes no Level 0 step log" in _policy_text()


@pytest.mark.parametrize("count, truncated", [(501, True), (500, False)])
def test_the_audit_cap_is_reported_only_when_files_are_left_out(folders: tuple, count: int, truncated: bool) -> None:
    """The 500-file cap stays and truncation is announced.

    Args:
        folders: Home, library and project folders.
        count: Number of Python files.
        truncated: Whether the warning is expected.
    """
    home, _, project = folders
    for index in range(count):
        (project / f"m{index:03}.py").write_bytes(b"")

    _, stderr = _graph(home, project)

    assert ("Text audit truncated (warning only): only the first 500" in stderr) is truncated


def test_without_a_terminal_auto_fix_is_selected_and_the_policy_says_so(folders: tuple) -> None:
    """A failing pre-flight check in a headless run is not put to the user.

    Args:
        folders: Home, library and project folders.
    """
    home, _, project = folders
    (project / "bom.py").write_bytes(bytes((0xEF, 0xBB, 0xBF)) + b"x = 1\n")

    report, _ = _graph(home, project)

    assert report["choice"] == "auto-fix"
    assert "without one, auto-fix is selected automatically" in _policy_text()


@pytest.mark.parametrize(
    "payload, kept",
    [
        (("zz-marker " + _CANDRABINDU).encode("utf-8"), "zz-marker " + _CANDRABINDU),
        (
            json.dumps({"prompt": "zz-json " + _CANDRABINDU}, ensure_ascii=False).encode("utf-8"),
            "zz-json " + _CANDRABINDU,
        ),
        (b"zz-marker " + bytes((0xE9,)), "zz-marker " + chr(92) + "xe9"),
    ],
)
def test_a_piped_prompt_is_read_as_utf8(folders: tuple, payload: bytes, kept: str) -> None:
    """UTF-8 text survives a cp1252 default; other bytes are escaped, not guessed.

    Args:
        folders: Home, library and project folders.
        payload: Bytes written to stdin.
        kept: Prompt the pipeline must hold.
    """
    stderr = _piped(folders, payload)

    assert f"user_message value: {kept}" in stderr, stderr[-4000:]


def test_a_stream_that_refuses_reconfiguration_is_logged_and_still_read(folders: tuple) -> None:
    """The bootstrap neither raises nor closes a stream it cannot replace.

    Args:
        folders: Home, library and project folders.
    """
    stderr = _piped(folders, b"zz-marker plain", "-c", _BROKEN_STDIN_SCRIPT)

    assert "could not reconfigure a standard stream" in stderr, stderr[-4000:]
    assert "user_message value: zz-marker plain" in stderr, stderr[-4000:]


def test_the_plugin_server_runs_no_text_audit_and_the_documents_say_so(folders: tuple) -> None:
    """``check_project`` returns only the path and encoding checks.

    Args:
        folders: Home, library and project folders.
    """
    home, _, project = folders
    (project / "mixed.py").write_bytes(b"a = 1\r\nb = 2\n")
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "sdlc_engine.mcp.servers.sdlc.server"], env=_env(home), cwd=str(home)
    )

    async def check() -> dict:
        """Call ``check_project`` once.

        Returns:
            dict: Decoded reply.
        """
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool("check_project", {"project_root": str(project)})
                return json.loads(result.content[0].text)

    reply = asyncio.run(asyncio.wait_for(check(), 90))

    assert sorted(reply) == ["encoding", "windows_path"]
    assert "do not run this policy" in _policy_text()
    for readme in ("README.md", "plugins/sdlc-tools/README.md"):
        assert "only in the pipeline" in " ".join((_ROOT / readme).read_text(encoding="utf-8").split())


@pytest.mark.parametrize(
    "run_name, expected",
    [
        ("__main__", ["STREAM utf-8 backslashreplace", "STREAM utf-8 backslashreplace"]),
        ("imported", ["STREAM cp1252 strict", "STREAM cp1252 backslashreplace"]),
    ],
)
def test_the_task_analyzer_uses_the_shared_bootstrap_only_when_run(
    folders: tuple, run_name: str, expected: list
) -> None:
    """Running the script configures the streams as the policy says; importing it leaves them alone.

    Args:
        folders: Home, library and project folders.
        run_name: Module name the file is executed under.
        expected: Stream state afterwards, stdout then stderr.
    """
    home, _, _ = folders
    env = _env(home)
    env.update(PYTHONUTF8="0", PYTHONIOENCODING="cp1252")
    argv = [sys.executable, "-c", _STREAMS_SCRIPT, str(_ANALYZER), run_name]
    done = subprocess.run(argv, cwd=home, env=env, capture_output=True, timeout=150, stdin=subprocess.DEVNULL)
    stderr = done.stderr.decode("utf-8", errors="replace")

    assert [line for line in stderr.splitlines() if line.startswith("STREAM ")] == expected, stderr[-4000:]


def test_every_own_stream_setup_is_listed_as_an_exception() -> None:
    """Each module that sets up its own streams is named in the policy."""
    found = set()
    for folder in ("sdlc_engine", "hooks", "scripts"):
        for path in (_ROOT / folder).rglob("*.py"):
            if _OWN_SETUP.search(path.read_text(encoding="utf-8", errors="replace")):
                found.add(path.relative_to(_ROOT).as_posix())
    found.discard("sdlc_engine/console_bootstrap.py")

    assert found
    assert [path for path in sorted(found) if f"`{path}`" not in _policy_text()] == []
