"""Policy #4 (recovery) as documented, driven through the compiled graph and the CLI.

Everything runs in child processes with a home folder of their own and only the
variables they need, so nothing calls a network or a model and no credential is
passed on. The graph tests simulate a terminal by replacing the streams of the
child. The Ctrl-C tests drive the CLI on a real terminal (a pseudo-terminal on
Linux and macOS, a new console on Windows) and send it a real interrupt.
"""

import json
import os
import shutil
import subprocess
import sys
import time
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
_SIGNAL = "received signal"
_STOPPED = "Run stopped"
_CONSOLE_SCRIPT = """
import ctypes, runpy, sys

ctypes.windll.kernel32.SetConsoleCtrlHandler(None, False)
log, flow = sys.argv[1], sys.argv[2]
sys.stderr = open(log, "w", encoding="utf-8", buffering=1)
sys.argv = [flow, *sys.argv[3:]]
runpy.run_path(flow, run_name="__main__")
"""
_KEYS_SCRIPT = """
import ctypes, sys, time
from ctypes import wintypes

kernel = ctypes.WinDLL("kernel32")


class Key(ctypes.Structure):
    _fields_ = [("down", wintypes.BOOL), ("repeat", wintypes.WORD), ("vk", wintypes.WORD),
                ("scan", wintypes.WORD), ("char", wintypes.WCHAR), ("state", wintypes.DWORD)]


class Record(ctypes.Structure):
    _fields_ = [("kind", wintypes.WORD), ("key", Key)]


kernel.FreeConsole()
if not kernel.AttachConsole(int(sys.argv[1])):
    sys.exit(3)
kernel.SetConsoleCtrlHandler(None, True)
if sys.argv[2] == "interrupt":
    kernel.GenerateConsoleCtrlEvent(0, 0)
    time.sleep(1)
else:
    kernel.CreateFileW.restype = wintypes.HANDLE
    handle = wintypes.HANDLE(kernel.CreateFileW("CONIN$", 0xC0000000, 3, None, 3, 0, None))
    records = [
        Record(1, Key(down, 1, 13 if char == chr(13) else 0, 0, char, 0))
        for char in sys.argv[3] + chr(13)
        for down in (True, False)
    ]
    done = wintypes.DWORD()
    kernel.WriteConsoleInputW(handle, (Record * len(records))(*records), len(records), ctypes.byref(done))
"""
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
        options: ``terminal`` (typed text, or None for KeyboardInterrupt) and ``state``.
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
    ids=["unknown", "keyboard-interrupt-without-cli", "end-of-input", "auto-fix", "skip"],
)
def test_the_prompt_warns_when_it_falls_back_to_auto_fix(folders: tuple, typed, rewritten, warned) -> None:
    """Anything but a recognised answer rewrites files and says so.

    Args:
        folders: Home and project folders.
        typed: Text typed at the prompt, or None to raise KeyboardInterrupt, which
            happens only when the graph runs without the CLI's signal handler.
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
    assert "Ctrl-C" not in report["screen"]


def _cli(folders: tuple, source: bytes) -> tuple:
    """Prepare a CLI run that reaches a Level 0 prompt.

    Args:
        folders: Home and project folders.
        source: Content of the project file.

    Returns:
        tuple: Arguments after the interpreter, and the environment.
    """
    home, project = folders
    library = home / "library"
    library.mkdir()
    (library / "ORCHESTRATION_TEMPLATE.md").write_text("# Template\n\nPlan the task.\n", encoding="utf-8")
    (library / "VERSION").write_text("1.0.0\n", encoding="utf-8")
    (project / "bom.py").write_bytes(source)
    argv = [str(_FLOW), "--invoked-by=implement", "--dry-run", f"--project={project}"]
    return argv, _env(home, CLAUDE_GLOBAL_LIB_PATH=str(library), CLAUDE_HOOK_MODE="0")


def _on_pty(folders: tuple, source: bytes, prompt: str, answer: Optional[str]) -> tuple:
    """Run the CLI on a pseudo-terminal and answer or interrupt one prompt.

    ``input()`` writes its question to stderr rather than the terminal when
    ``readline`` is not loaded, so both streams are watched. After SIGINT some
    C libraries keep the process until the blocked read returns, so a run that
    has reported the signal and is still alive is given an Enter.

    Args:
        folders: Home and project folders.
        source: Content of the project file.
        prompt: Text that shows the prompt is open.
        answer: Line to type, or None to deliver SIGINT.

    Returns:
        tuple: Exit code and the text written to stderr.
    """
    import pty
    import select
    import signal

    home, project = folders
    argv, env = _cli(folders, source)
    master, slave = pty.openpty()
    log = home / "stderr.txt"
    screen = b""
    deadline = time.monotonic() + 150
    with log.open("wb") as errors:
        child = subprocess.Popen(
            [sys.executable, *argv], cwd=project, env=env, stdin=slave, stdout=slave, stderr=errors
        )
        os.close(slave)
        answered = False
        nudge_at = None
        try:
            while child.poll() is None:
                assert time.monotonic() < deadline, screen[-2000:]
                if select.select([master], [], [], 0.2)[0]:
                    try:
                        screen += os.read(master, 4096)
                    except OSError:
                        time.sleep(0.2)
                if not answered and prompt.encode() in screen + log.read_bytes():
                    answered = True
                    time.sleep(1)
                    if answer is None:
                        child.send_signal(signal.SIGINT)
                        nudge_at = time.monotonic() + 10
                    else:
                        os.write(master, answer.encode() + b"\n")
                if nudge_at is not None and time.monotonic() > nudge_at and _SIGNAL.encode() in log.read_bytes():
                    nudge_at = None
                    os.write(master, b"\n")
        finally:
            child.kill()
            child.wait()
            os.close(master)
    assert answered, log.read_text(encoding="utf-8", errors="replace")[-3000:]
    return child.returncode, log.read_text(encoding="utf-8", errors="replace")


@pytest.mark.skipif(sys.platform == "win32", reason="needs a POSIX pseudo-terminal")
@pytest.mark.parametrize("answer, rewritten", [(None, False), ("no", True)], ids=["sigint", "unknown-answer"])
def test_cli_ctrl_c_at_the_fix_prompt_ends_the_run_without_rewriting(folders: tuple, answer, rewritten) -> None:
    """A real SIGINT selects nothing; an unrecognised answer selects auto-fix.

    Args:
        folders: Home and project folders.
        answer: Line typed at the prompt, or None for SIGINT.
        rewritten: Whether the file is expected to change.
    """
    _, project = folders

    code, stderr = _on_pty(folders, _BOM_SOURCE, "Your choice", answer)

    assert code == 0, stderr[-3000:]
    assert (project / "bom.py").read_bytes() == (_CLEAN if rewritten else _BOM_SOURCE)
    assert (_WARNING in stderr) is rewritten
    assert (_SIGNAL in stderr) is (answer is None)
    if answer is None:
        trace = json.loads((project / "flow-trace.json").read_text(encoding="utf-8"))
        assert trace["status"] == "interrupted"
    assert "No further fix is applied and `preflight_status` is not set to `BLOCKED`" in _policy_text()


@pytest.mark.skipif(sys.platform == "win32", reason="needs a POSIX pseudo-terminal")
@pytest.mark.parametrize("answer, code, stopped", [(None, 0, False), ("abort", 1, True)], ids=["sigint", "abort"])
def test_cli_ctrl_c_at_the_gate_is_not_an_abort(folders: tuple, answer, code: int, stopped: bool) -> None:
    """Only ``abort`` blocks the run; a real SIGINT ends it with exit code 0.

    Args:
        folders: Home and project folders.
        answer: Line typed at the gate, or None for SIGINT.
        code: Expected exit code.
        stopped: Whether the run is expected to be blocked.
    """
    returned, stderr = _on_pty(folders, b"x = 1\x00\n", "continue/abort]", answer)

    assert returned == code, stderr[-3000:]
    assert (_STOPPED in stderr) is stopped
    assert (_SIGNAL in stderr) is (answer is None)
    assert "`abort` or end of input stops it" in _policy_text()


@pytest.mark.skipif(sys.platform != "win32", reason="needs a Windows console")
@pytest.mark.parametrize("interrupt, typed", [(True, ""), (False, "skip")], ids=["ctrl-c-then-enter", "skip"])
def test_console_ctrl_c_does_not_stop_the_prompt(folders: tuple, interrupt: bool, typed: str) -> None:
    """On a Windows console Ctrl-C leaves the prompt open and the next answer counts.

    Args:
        folders: Home and project folders.
        interrupt: Whether Ctrl-C is sent before the answer.
        typed: Line typed at the prompt.
    """
    home, project = folders
    argv, env = _cli(folders, _BOM_SOURCE)
    log = home / "stderr.txt"
    startup = subprocess.STARTUPINFO()
    startup.dwFlags = subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = 0

    def send(*keys: str) -> None:
        """Send Ctrl-C or a typed line to the console of the child."""
        subprocess.run(
            [sys.executable, "-c", _KEYS_SCRIPT, str(child.pid), *keys],
            env=env,
            creationflags=subprocess.CREATE_NO_WINDOW,
            timeout=30,
            check=True,
        )

    child = subprocess.Popen(
        [sys.executable, "-c", _CONSOLE_SCRIPT, str(log), *argv],
        cwd=project,
        env=env,
        creationflags=subprocess.CREATE_NEW_CONSOLE,
        startupinfo=startup,
    )
    try:
        deadline = time.monotonic() + 90
        while not (log.exists() and "Encoding check failed" in log.read_text(encoding="utf-8")):
            assert child.poll() is None and time.monotonic() < deadline
            time.sleep(0.5)
        time.sleep(3)
        if interrupt:
            send("interrupt")
            time.sleep(5)
            assert child.poll() is None
            assert (project / "bom.py").read_bytes() == _BOM_SOURCE
        send("type", typed)
        code = child.wait(timeout=90)
    finally:
        child.kill()
    stderr = log.read_text(encoding="utf-8")

    assert code == 0, stderr[-3000:]
    assert (project / "bom.py").read_bytes() == (_CLEAN if interrupt else _BOM_SOURCE)
    assert (_SIGNAL in stderr) is interrupt
    assert "The answer typed next is still obeyed" in _policy_text()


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
