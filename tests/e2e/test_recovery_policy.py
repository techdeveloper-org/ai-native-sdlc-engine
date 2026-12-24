"""Policy #4 (recovery) as documented, driven through the compiled graph and the CLI.

Everything runs in child processes with a home folder of their own and only the
variables they need, so nothing calls a network or a model and no credential is
passed on. A terminal is simulated by replacing the streams of the child.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

import pytest

pytestmark = pytest.mark.e2e

_ROOT = Path(__file__).resolve().parents[2]
_FLOW = _ROOT / "scripts" / "3-level-flow.py"
_POLICY = _ROOT / "policies" / "recovery-policy.md"
_PASSED_ON = ("SYSTEMROOT", "TEMP", "TMP")
_BOM = b"\xef\xbb\xbf"
_BOM_SOURCE = _BOM + b"x = 1\n"
_CLEAN = b"x = 1\n"
_WARNING = "[LEVEL 0] WARNING:"
_TABLE = "VALIDATION CHECKS"
_GRAPH_SCRIPT = """
import builtins, io, json, sys

options = json.loads(sys.argv[2])


class Terminal(io.StringIO):
    def isatty(self):
        return True

    def reconfigure(self, **kwargs):
        pass


real_stdout = sys.stdout
screen = None
if "terminal" in options:
    screen = Terminal()
    sys.stdin, sys.stdout = Terminal(options["terminal"] or ""), screen
    if options["terminal"] is None:
        def interrupted(prompt=""):
            raise KeyboardInterrupt

        builtins.input = interrupted

from sdlc_engine.pipeline.orchestrator import create_flow_graph, create_initial_state

state = create_initial_state(project_root=sys.argv[1], user_message="x")
state.update(options.get("state", {}))
config = {"configurable": {"thread_id": "recovery-policy"}, "recursion_limit": 100}
visited, merged = [], {}
for chunk in create_flow_graph(hook_mode=True).stream(state, config, stream_mode="updates"):
    for node, update in chunk.items():
        visited.append(node)
        merged.update(update or {})
    if "preflight_guard_escalate" in chunk:
        break
report = {
    "visited": visited,
    "status": merged.get("preflight_status"),
    "choice": merged.get("preflight_user_choice"),
    "count": merged.get("preflight_retry_count"),
    "screen": screen.getvalue() if screen else "",
}
real_stdout.write("REPORT " + json.dumps(report) + chr(10))
"""


def _env(home: Path, **extra: str) -> dict:
    """Build the scrubbed environment of a child process.

    Args:
        home: Home folder for the process.
        **extra: Variables added for one test.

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
        **extra,
    )
    return env


@pytest.fixture
def folders(tmp_path: Path) -> tuple:
    """Create an isolated home folder and an empty git project.

    Args:
        tmp_path: Temporary directory.

    Returns:
        tuple: Home and project folders.
    """
    home, project = tmp_path / "home", tmp_path / "project"
    home.mkdir()
    project.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=project, check=True)
    return home, project


def _graph(folders: tuple, options: Optional[dict] = None, **extra: str) -> tuple:
    """Run the compiled graph up to the end of Level 0.

    Args:
        folders: Home and project folders.
        options: ``terminal`` (typed text, or None for Ctrl-C) and ``state``.
        **extra: Environment variables for the run.

    Returns:
        tuple: The run report and the text written to stderr.
    """
    home, project = folders
    done = subprocess.run(
        [sys.executable, "-c", _GRAPH_SCRIPT, str(project), json.dumps(options or {})],
        cwd=home,
        env=_env(home, **extra),
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=150,
        stdin=subprocess.DEVNULL,
    )
    marked = [line for line in done.stdout.splitlines() if line.startswith("REPORT ")]
    assert marked, done.stderr[-4000:]
    return json.loads(marked[0].split(" ", 1)[1]), done.stderr


def _policy_text() -> str:
    """Return the policy with line breaks folded, so a sentence can be searched.

    Returns:
        str: Policy text on one line.
    """
    return " ".join(_POLICY.read_text(encoding="utf-8").split())


def test_every_rewritten_file_keeps_its_own_diff(folders: tuple) -> None:
    """Five rewritten files leave five diffs, each naming its file.

    Args:
        folders: Home and project folders.
    """
    home, project = folders
    for index in range(3):
        (project / f"bom{index}.py").write_bytes(_BOM_SOURCE)
    for index in range(2):
        (project / f"path{index}.py").write_bytes(b"# see C:\\data\\tools\\run\nx = 1\n")

    report, _ = _graph(folders)

    assert report["status"] == "OK"
    diffs = list(home.rglob("*.diff"))
    assert len(diffs) == 5
    for stem in ("bom0", "bom1", "bom2", "path0", "path1"):
        owners = [diff for diff in diffs if f"_{stem}_" in diff.name]
        assert len(owners) == 1
        assert f"{stem}.py" in owners[0].read_text(encoding="utf-8")


def test_without_a_terminal_only_failing_checks_are_printed(folders: tuple) -> None:
    """A piped run prints no PASS/FAIL table and no defaulting warning.

    Args:
        folders: Home and project folders.
    """
    _, project = folders
    (project / "bom.py").write_bytes(_BOM_SOURCE)

    report, stderr = _graph(folders)

    assert report["choice"] == "auto-fix"
    assert "[LEVEL 0] Encoding check failed" in stderr
    assert "Windows path check failed" not in stderr
    assert _TABLE not in stderr and "[PASS]" not in stderr
    assert _WARNING not in stderr
    assert "The PASS/FAIL table is shown on a terminal only" in _policy_text()


@pytest.mark.parametrize(
    "typed, rewritten, warned",
    [("no\n", True, True), (None, True, True), ("", True, True), ("auto-fix\n", True, False), ("skip\n", False, False)],
    ids=["unknown", "ctrl-c", "end-of-input", "auto-fix", "skip"],
)
def test_the_prompt_warns_when_it_falls_back_to_auto_fix(folders: tuple, typed, rewritten, warned) -> None:
    """Anything but a recognised answer rewrites files and says so.

    Args:
        folders: Home and project folders.
        typed: Text typed at the prompt, or None for Ctrl-C.
        rewritten: Whether the file is expected to change.
        warned: Whether the warning is expected.
    """
    _, project = folders
    (project / "bom.py").write_bytes(_BOM_SOURCE)

    report, stderr = _graph(folders, {"terminal": typed})

    assert (project / "bom.py").read_bytes() == (_CLEAN if rewritten else _BOM_SOURCE)
    assert (_WARNING in stderr) is warned
    assert _TABLE in report["screen"]
    assert "selects auto-fix, which rewrites files" in report["screen"]


@pytest.mark.parametrize("blocked", [True, False], ids=["unusable", "usable"])
def test_an_unusable_log_folder_warns_instead_of_crashing(folders: tuple, blocked: bool) -> None:
    """A file where the session folder belongs leaves files untouched and the run alive.

    Args:
        folders: Home and project folders.
        blocked: Whether the session log folder cannot be created.
    """
    home, project = folders
    (project / "bom.py").write_bytes(_BOM_SOURCE)
    if blocked:
        (home / "logs").mkdir()
        (home / "logs" / "sessions").write_bytes(b"")

    report, stderr = _graph(folders, {"state": {"session_id": "recovery-e2e"}})

    assert report["visited"][-1] == "preflight_guard_escalate"
    assert ("Session log folder is unavailable" in stderr) is blocked
    assert (project / "bom.py").read_bytes() == (_BOM_SOURCE if blocked else _CLEAN)


@pytest.mark.parametrize("strict, status", [("1", "BLOCKED"), ("0", "FAILED")])
def test_force_continue_keeps_failed_unless_strict_blocks(folders: tuple, strict: str, status: str) -> None:
    """The fourth pass runs no fix; strict mode then blocks the run.

    Args:
        folders: Home and project folders.
        strict: Value of ``SDLC_STRICT_PREFLIGHT``.
        status: Expected final status.
    """
    _, project = folders
    (project / "bom.py").write_bytes(_BOM_SOURCE)

    report, _ = _graph(folders, {"state": {"preflight_retry_count": 3}}, SDLC_STRICT_PREFLIGHT=strict)

    assert (report["choice"], report["count"], report["status"]) == ("force_continue", 4, status)
    assert "fix_preflight_guard" not in report["visited"]
    assert (project / "bom.py").read_bytes() == _BOM_SOURCE


@pytest.mark.parametrize("source, asked", [(b"x = 1\x00\n", False), (_BOM_SOURCE, True)], ids=["manual", "fixable"])
def test_a_manual_only_failure_leaves_without_a_question(folders: tuple, source: bytes, asked: bool) -> None:
    """Findings no fix can repair skip the recovery nodes.

    Args:
        folders: Home and project folders.
        source: Content of the project file.
        asked: Whether the recovery nodes are expected to run.
    """
    _, project = folders
    (project / "a.py").write_bytes(source)

    report, _ = _graph(folders)

    assert ("ask_preflight_guard_fix" in report["visited"]) is asked
    assert ("fix_preflight_guard" in report["visited"]) is asked


@pytest.mark.parametrize("command, rewritten", [("implement", True), ("plan", False)])
def test_dry_run_still_rewrites_but_plan_does_not(folders: tuple, command: str, rewritten: bool) -> None:
    """``--dry-run`` is not read-only at Level 0.

    Args:
        folders: Home and project folders.
        command: Value of ``--invoked-by``.
        rewritten: Whether the file is expected to change.
    """
    home, project = folders
    library = home / "library"
    library.mkdir()
    (library / "ORCHESTRATION_TEMPLATE.md").write_text("# Template\n\nPlan the task.\n", encoding="utf-8")
    (library / "VERSION").write_text("1.0.0\n", encoding="utf-8")
    (project / "bom.py").write_bytes(_BOM_SOURCE)
    argv = [sys.executable, str(_FLOW), f"--invoked-by={command}", "--dry-run", "--summary", f"--project={project}"]

    done = subprocess.run(
        argv,
        cwd=project,
        env=_env(home, CLAUDE_GLOBAL_LIB_PATH=str(library), CLAUDE_HOOK_MODE="0"),
        capture_output=True,
        timeout=150,
        stdin=subprocess.DEVNULL,
    )

    assert (project / "bom.py").read_bytes() == (_CLEAN if rewritten else _BOM_SOURCE), done.stderr[-3000:]
    assert "`--dry-run` does not protect files from Level 0" in _policy_text()
