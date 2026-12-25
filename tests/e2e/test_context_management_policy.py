"""E2E tests for policy #9: what Level 1 records about context, and what it does not.

Graph tests run the real compiled graph up to sdlc_init in their own process with
a throwaway home, offline, and write the flow trace from the resulting state.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.e2e

_ROOT = Path(__file__).resolve().parents[2]
_PASSED_ON = ("SYSTEMROOT", "TEMP", "TMP")
_MONITOR = _ROOT / "sdlc_engine" / "context" / "architecture" / "context_monitor.py"
_SIZE_MESSAGE = "Context usage at"
_GRAPH_SCRIPT = """
import json, sys
from pathlib import Path
from sdlc_engine.context.flow_trace_converter import write_flow_trace_json
from sdlc_engine.pipeline.orchestrator import create_flow_graph, create_initial_state

state = create_initial_state(project_root=sys.argv[1], user_message="x")
config = {"configurable": {"thread_id": "context-management-policy"}}
report, final, done, returned = {}, {}, False, set()
stream = create_flow_graph(hook_mode=True).stream(state, config, stream_mode=["updates", "values"])
for mode, chunk in stream:
    if mode == "values":
        final = chunk
        if done:
            break
        continue
    for update in chunk.values():
        returned.update(update or {})
    if chunk.get("level1_context"):
        report["loaded_text"] = json.dumps(chunk["level1_context"]["context_data"])
    done = "sdlc_init" in chunk
trace_file = write_flow_trace_json(final, Path(sys.argv[2]))
report["trace_text"] = trace_file.read_text(encoding="utf-8")
entry = [e for e in json.loads(report["trace_text"])["pipeline"] if e["step"] == "LEVEL_1_CONTEXT"][0]
report["traced"] = entry["policy_output"]["files_loaded"]
report["state_keys"] = sorted(final)
report["returned_keys"] = sorted(returned)
report["state_text"] = json.dumps(final, default=str)
report["bytes"] = final.get("context_total_bytes")
print("REPORT " + json.dumps(report))
"""


def _env(home: Path) -> dict:
    """Build a minimal offline environment rooted in a throwaway home.

    Args:
        home: Home folder of the child process.

    Returns:
        dict: Environment variables for the child process.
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


def _run(args: list, home: Path, cwd: Path) -> subprocess.CompletedProcess:
    """Run the Python interpreter with the throwaway environment.

    Args:
        args: Interpreter arguments.
        home: Home folder of the child process.
        cwd: Working directory of the child process.

    Returns:
        subprocess.CompletedProcess: The finished process.
    """
    return subprocess.run(
        [sys.executable, *args],
        cwd=cwd,
        env=_env(home),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=150,
        stdin=subprocess.DEVNULL,
    )


def _graph(tmp_path: Path, files: dict) -> dict:
    """Run the compiled graph on a new project, with the project as current directory.

    Args:
        tmp_path: Temporary directory.
        files: File name to bytes, written into the project.

    Returns:
        dict: What the run loaded, returned, kept and traced, plus its stderr.
    """
    project, traces = tmp_path / "project", tmp_path / "traces"
    project.mkdir()
    traces.mkdir()
    for name, content in files.items():
        (project / name).write_bytes(content)
    subprocess.run(["git", "init", "-q"], cwd=project, check=True)

    done = _run(["-c", _GRAPH_SCRIPT, str(project), str(traces)], tmp_path / "home", project)

    marked = [line for line in done.stdout.splitlines() if line.startswith("REPORT ")]
    assert marked, done.stderr[-4000:]
    report = json.loads(marked[0].split(" ", 1)[1])
    report["stderr"] = done.stderr
    return report


def _plant(folder: Path, size: int) -> None:
    """Create a log file of a known size in a folder.

    Args:
        folder: Folder to create.
        size: Characters to write.
    """
    folder.mkdir(parents=True)
    (folder / "planted.log").write_text("a" * size, encoding="utf-8")


def test_loaded_files_and_bytes_are_recorded_and_no_percentage_is(tmp_path: Path) -> None:
    """Files read are named and sized; no context percentage comes from any folder."""
    readme = b"UNIQUE-README-SENTENCE\n"
    _plant(tmp_path / "home" / ".claude" / "logs" / "sessions" / "old", 400_000)

    report = _graph(tmp_path, {"README.md": readme, "notes.log": b"a" * 400_000})

    assert report["traced"] == ["README"]
    assert report["bytes"] == len(readme)
    for key in ("context_percentage", "context_threshold_exceeded", "context_estimated_tokens"):
        assert key not in report["returned_keys"]
        assert key not in report["state_keys"]
    assert "context_percentage" not in report["trace_text"]
    assert "context_pct" not in report["trace_text"]


def test_loaded_text_does_not_stay_in_state(tmp_path: Path) -> None:
    """The loader holds the file text, and nothing after the cleanup node does."""
    report = _graph(tmp_path, {"README.md": b"UNIQUE-README-SENTENCE\n"})

    assert "UNIQUE-README-SENTENCE" in report["loaded_text"]
    assert "UNIQUE-README-SENTENCE" not in report["state_text"]
    assert "UNIQUE-README-SENTENCE" not in report["trace_text"]


def test_a_large_load_raises_no_context_usage_message(tmp_path: Path) -> None:
    """Megabytes of project text are counted and reported as nothing about context usage."""
    body = b"\x80" * 999_000

    report = _graph(tmp_path, {"SRS.md": body, "README.md": body, "CLAUDE.md": body})

    assert report["bytes"] > 8_500_000
    assert report["traced"] == ["SRS", "README", "CLAUDE.md"]
    assert _SIZE_MESSAGE not in report["stderr"]


def test_monitor_reads_the_shared_sessions_root_by_default(tmp_path: Path) -> None:
    """Without a folder argument the monitor reads the newest shared session folder."""
    home = tmp_path / "home"
    _plant(home / ".claude" / "memory" / "logs" / "sessions" / "SESSION-1", 4_000)
    _plant(home / ".claude" / "logs" / "sessions" / "legacy", 8_000)

    done = _run([str(_MONITOR), "--json"], home, tmp_path)

    info = json.loads(done.stdout)
    assert Path(info["session_dir"]).name == "SESSION-1"
    assert info["estimated_tokens"] == 1_000


def test_monitor_never_reads_the_current_directory(tmp_path: Path) -> None:
    """With no sessions root the monitor counts nothing, whatever the current directory holds."""
    cwd = tmp_path / "work"
    _plant(cwd, 4_000)

    done = _run([str(_MONITOR), "--json"], tmp_path / "home", cwd)

    info = json.loads(done.stdout)
    assert (info["files_analysed"], info["estimated_tokens"]) == (0, 0)


def test_env_example_offers_no_context_budget() -> None:
    """The example environment file names no setting the engine does not read."""
    assert "MAX_CONTEXT_TOKENS" not in (_ROOT / ".env.example").read_text(encoding="utf-8")
