"""Whatever is imported first, the compiled graph keeps its dry-run guard (#377).

``nodes`` and ``pipeline`` import each other. With nothing preloaded by the
package, entering through ``nodes`` or the GitHub integration once left the step
wrappers on a stand-in that ran every step, dry run or not.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.e2e

_ROOT = Path(__file__).resolve().parents[2]
_PASSED_ON = ("PATH", "SYSTEMROOT", "TEMP", "TMP")
_PROGRAM = """
import importlib, os, sys

importlib.import_module(sys.argv[1])

from sdlc_engine.nodes import issue_and_branch_wrapper as wrapper
from sdlc_engine.pipeline import subgraph
from sdlc_engine.pipeline.orchestrator import create_flow_graph

assert wrapper._run_step is subgraph._run_step
called = []
wrapper.step2_github_issue_creation = lambda state: called.append(1) or {"step2_status": "OK"}
node = create_flow_graph(hook_mode=True).nodes["sdlc_step2_issue_tracking"]
state = {"session_id": "import-order", "project_root": os.getcwd()}

os.environ["CLAUDE_DRY_RUN"] = "1"
node.invoke(state)
assert called == [], "a dry run reached the issue tracker"

del os.environ["CLAUDE_DRY_RUN"]
node.invoke(state)
assert called == [1], "a normal run did not reach the issue tracker"
"""


@pytest.mark.parametrize(
    "first_import",
    [
        "sdlc_engine.nodes",
        "sdlc_engine.nodes.issue_and_branch_wrapper",
        "sdlc_engine.integrations.github",
        "sdlc_engine.github",
        "sdlc_engine.pipeline.orchestrator",
    ],
)
def test_dry_run_guard_survives_the_first_import(tmp_path: Path, first_import: str) -> None:
    """A dry run skips the tracker and a normal run reaches it.

    Args:
        tmp_path: Temporary directory used as home and project.
        first_import: Module imported before anything else of the engine.
    """
    env = {name: os.environ[name] for name in _PASSED_ON if name in os.environ}
    env.update(
        HOME=str(tmp_path),
        USERPROFILE=str(tmp_path),
        SDLC_HOME=str(tmp_path),
        PYTHONPATH=os.pathsep.join([str(_ROOT), *filter(None, sys.path)]),
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
    )
    done = subprocess.run(
        [sys.executable, "-c", _PROGRAM, first_import],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        stdin=subprocess.DEVNULL,
        timeout=120,
    )
    assert done.returncode == 0, done.stderr[-4000:]
