"""Level 0 backup log lines, read from a run of the compiled graph.

The graph runs in a child process with a home folder of its own and only the
variables it needs, so nothing calls a network or a model.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.e2e

_ROOT = Path(__file__).resolve().parents[2]
_PASSED_ON = ("SYSTEMROOT", "TEMP", "TMP")
_BOM = bytes((0xEF, 0xBB, 0xBF))
_FIXED = "FIX_NODE_RAN"
_LEVEL_0_ONLY = f"""
import sys
from sdlc_engine.pipeline.orchestrator import create_flow_graph, create_initial_state

state = create_initial_state(project_root=sys.argv[1], user_message="x")
config = {{"configurable": {{"thread_id": "backup-log-lines"}}}}
merged = False
for chunk in create_flow_graph(hook_mode=True).stream(state, config, stream_mode="updates"):
    if "fix_preflight_guard" in chunk:
        print("{_FIXED}")
        break
    if merged and "ask_preflight_guard_fix" not in chunk:
        break
    merged = merged or "preflight_guard_merge" in chunk
"""


def _level_0(home: Path, project: Path) -> subprocess.CompletedProcess:
    """Run Level 0 of the compiled graph on a project.

    Args:
        home: Home folder for the process.
        project: Project the pipeline works on.

    Returns:
        subprocess.CompletedProcess: Finished run; the log is on stderr.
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
        [sys.executable, "-c", _LEVEL_0_ONLY, str(project)],
        cwd=home,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=150,
        stdin=subprocess.DEVNULL,
    )


@pytest.mark.parametrize("source, fixed", [(_BOM + b"x = 1\n", True), (b"x = 1\n", False)])
def test_backup_lines_appear_with_paths_only_when_a_file_is_fixed(tmp_path: Path, source: bytes, fixed: bool) -> None:
    """A rewritten file is logged by name; a clean file produces no backup line.

    Args:
        tmp_path: Temporary directory.
        source: Bytes of the one source file.
        fixed: Whether Level 0 has to rewrite it.
    """
    home, project = tmp_path / "home", tmp_path / "project"
    home.mkdir()
    project.mkdir()
    target = project / "app.py"
    target.write_bytes(source)

    done = _level_0(home, project)

    assert done.returncode == 0, done.stderr[-4000:]
    assert (_FIXED in done.stdout) is fixed
    created = [line for line in done.stderr.splitlines() if "Backup created successfully:" in line]
    diffs = [line for line in done.stderr.splitlines() if "Diff generated successfully:" in line]
    if not fixed:
        assert created == [] and diffs == []
        return
    assert target.read_bytes() == b"x = 1\n"
    assert len(created) == 1 and len(diffs) == 1
    assert f"Backup created successfully: {target} -> {home}" in created[0]
    assert diffs[0].endswith(".diff")
    assert "%s" not in created[0] + diffs[0]
