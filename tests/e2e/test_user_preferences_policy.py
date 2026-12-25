"""E2E tests for policy #5: what the history count records, and what it does not.

The graph tests run the real compiled graph up to sdlc_init; the command-line
tests run the documented `python -m` command. All use a throwaway home, offline.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

pytestmark = pytest.mark.e2e

_ROOT = Path(__file__).resolve().parents[2]
_MODULE = "sdlc_engine.context.architecture.preference_tracker"
_PASSED_ON = ("SYSTEMROOT", "TEMP", "TMP")
_GRAPH_SCRIPT = """
import json, sys, time
from sdlc_engine.pipeline.orchestrator import create_flow_graph, create_initial_state

state = create_initial_state(project_root=sys.argv[1], user_message="x")
config = {"configurable": {"thread_id": "preferences-policy"}}
report = {}
started = time.perf_counter()
for chunk in create_flow_graph(hook_mode=True).stream(state, config, stream_mode="updates"):
    for node, update in chunk.items():
        for key in ("preferences_data", "user_preferences_context"):
            if key in (update or {}):
                report.setdefault(key, update[key])
    if "sdlc_init" in chunk:
        break
report["seconds"] = time.perf_counter() - started
print("REPORT " + json.dumps(report))
"""


def _run(home: Path, *args: str) -> subprocess.CompletedProcess:
    """Run the interpreter from the engine root with a scrubbed environment.

    Args:
        home: Home folder for the process.
        *args: Interpreter arguments.

    Returns:
        subprocess.CompletedProcess: The finished process.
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
    return subprocess.run(
        [sys.executable, *args],
        cwd=_ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=150,
        stdin=subprocess.DEVNULL,
    )


def _sessions_root(home: Path) -> Path:
    """Return the pipeline's sessions root under a home folder.

    Args:
        home: Home folder.

    Returns:
        Path: The sessions root.
    """
    return home / ".claude" / "memory" / "logs" / "sessions"


def _session(root: Path, name: str, *texts: str) -> None:
    """Create one session folder with one file per text.

    Args:
        root: Sessions root.
        name: Session folder name.
        *texts: File contents.
    """
    folder = root / name
    folder.mkdir(parents=True)
    for index, text in enumerate(texts):
        (folder / ("note%d.md" % index)).write_text(text, encoding="utf-8")


def _graph(tmp_path: Path, home: Path) -> dict:
    """Run the compiled graph up to sdlc_init on an empty project.

    Args:
        tmp_path: Temporary directory.
        home: Home folder for the process.

    Returns:
        dict: The preference state fields the run produced, and the seconds the\n        run took.
    """
    project = tmp_path / "project"
    project.mkdir(parents=True)
    subprocess.run(["git", "init", "-q"], cwd=project, check=True)
    done = _run(home, "-c", _GRAPH_SCRIPT, str(project))
    marked = [line for line in done.stdout.splitlines() if line.startswith("REPORT ")]
    assert marked, done.stderr[-4000:]
    return json.loads(marked[0].split(" ", 1)[1])


def _counts(prefs: dict, key: str) -> dict:
    """Map each listed name to its count.

    Args:
        prefs: A preference report.
        key: Result list to read.

    Returns:
        dict: Name to count.
    """
    return {item["name"]: item["count"] for item in prefs[key]}


def test_graph_counts_whole_words_once_per_session(tmp_path: Path) -> None:
    """Three sessions list a name; three files, substrings and old loose files do not."""
    home = tmp_path / "home"
    root = _sessions_root(home)
    for index in range(3):
        _session(root, "mention-%d" % index, "used python-core; do not refactor")
        _session(root, "substring-%d" % index, "latest prefix capital")
    _session(root, "one-session", "redis-core", "redis-core", "redis-core")
    now = time.time()
    for index in range(28):
        loose = root / ("loose-%02d.log" % index)
        loose.write_text("graphql-core" if index < 3 else "json-core" if index > 24 else "-", encoding="utf-8")
        stamp = now - (28 - index) * 60
        os.utime(loose, (stamp, stamp))

    report = _graph(tmp_path, home)
    prefs = report["preferences_data"]

    skills = _counts(prefs, "preferred_skills")
    assert skills["python-core"] == 3
    assert skills["json-core"] == 3
    assert "redis-core" not in skills
    assert "graphql-core" not in skills
    tasks = _counts(prefs, "common_task_types")
    assert tasks["refactor"] >= 3
    assert not {"testing", "bug_fix", "api_development"} & set(tasks)
    assert all(item["score"] <= 1 for item in prefs["preferred_skills"])
    assert report["user_preferences_context"]["skill_hints"] == prefs["preferred_skills"]


def test_graph_sets_the_unread_context_field_with_nothing_learned(tmp_path: Path) -> None:
    """With no history the lists are empty and the context field still holds its fixed values."""
    report = _graph(tmp_path, tmp_path / "home")

    assert report["preferences_data"]["preferred_skills"] == []
    assert report["user_preferences_context"]["model_hint"] == ""
    assert report["user_preferences_context"]["complexity_threshold"] == 7


def test_graph_stays_fast_on_large_logs(tmp_path: Path) -> None:
    """Megabyte logs add seconds at most; a name at the end counts and substrings do not.

    The time is compared with a run on no history, so a slow machine does not
    fail it. A pattern tried at every character adds over 20 seconds here.
    """
    home = tmp_path / "home"
    filler = ("latest prefix capital " * 46_000)[:999_900]
    for index in range(8):
        _session(_sessions_root(home), "big-%d" % index, filler + (" python-core" if index < 3 else ""))

    empty = _graph(tmp_path / "empty-run", tmp_path / "empty-home")
    big = _graph(tmp_path / "big-run", home)

    prefs = big["preferences_data"]
    assert _counts(prefs, "preferred_skills") == {"python-core": 3}
    assert not {"testing", "bug_fix", "api_development"} & set(_counts(prefs, "common_task_types"))
    assert big["seconds"] - empty["seconds"] < 12


def test_documented_command_reads_the_sessions_root_and_update_replaces(tmp_path: Path) -> None:
    """The command runs, finds the pipeline's sessions and does not add counts on each save."""
    for index in range(3):
        _session(_sessions_root(tmp_path), "s%d" % index, "python-core")

    for _ in range(3):
        done = _run(tmp_path, "-m", _MODULE, "--update")
        assert done.returncode == 0, done.stderr[-4000:]

    stored = json.loads((tmp_path / ".claude" / "memory" / "user-preferences.json").read_text(encoding="utf-8"))
    assert stored["preferred_skills"] == [{"name": "python-core", "count": 3, "score": 1.0}]


@pytest.mark.parametrize("stored", ['{"technology_preferences": {"testing": "skip"}}', "[1, 2]", "not json"])
def test_stored_file_without_the_expected_keys_is_reported(tmp_path: Path, stored: str) -> None:
    """A foreign or broken preferences file yields an empty report instead of a traceback."""
    memory = tmp_path / ".claude" / "memory"
    memory.mkdir(parents=True)
    (memory / "user-preferences.json").write_text(stored, encoding="utf-8")

    done = _run(tmp_path, "-m", _MODULE, "--show-stored")

    assert done.returncode == 0, done.stderr[-4000:]
    assert "(none above threshold)" in done.stdout


def test_stored_list_entries_lacking_keys_are_left_out(tmp_path: Path) -> None:
    """A complete stored entry is reported; an incomplete or malformed one is dropped."""
    memory = tmp_path / ".claude" / "memory"
    memory.mkdir(parents=True)
    entries = [
        {"name": "kept-skill", "count": 4, "score": 0.5},
        {"name": "no-score", "count": 4},
        {"name": "text-score", "count": 4, "score": "high"},
        "just-a-name",
    ]
    stored = {"preferred_skills": entries, "preferred_agents": [{"name": "a"}], "common_task_types": 7}
    (memory / "user-preferences.json").write_text(json.dumps(stored), encoding="utf-8")

    done = _run(tmp_path, "-m", _MODULE, "--show-stored")

    assert done.returncode == 0, done.stderr[-4000:]
    assert "kept-skill" in done.stdout
    assert not [name for name in ("no-score", "text-score", "just-a-name") if name in done.stdout]
    assert done.stdout.count("(none above threshold)") == 2
