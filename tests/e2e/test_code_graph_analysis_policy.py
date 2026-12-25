"""E2E tests for policy #11: what the code graph analysis scores and reports.

Each test runs the real compiled graph in its own process with a throwaway home,
offline; GitHub issue and branch creation are replaced by local fakes.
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

_GRAPH_SCRIPT = """
import json, sys
from pathlib import Path

root, networkx = Path(sys.argv[1]), sys.argv[3]
rounds = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
if networkx == "missing":
    sys.modules["networkx"] = None

import sdlc_engine.nodes.issue_and_branch_wrapper as issues

issues.step2_github_issue_creation = lambda state: {"step2_issue_id": "1", "step2_issue_created": True}
issues.step3_branch_creation = lambda state: {"step3_branch_name": "f", "step3_branch_created": True}

from sdlc_engine.pipeline.checkpointer import get_invoke_config
from sdlc_engine.pipeline.orchestrator import create_flow_graph, create_initial_state

keys = (
    "complexity_score",
    "graph_complexity_score",
    "combined_complexity_score",
    "graph_metrics",
    "step1_complexity_injected",
    "orchestration_prompt",
)
reports = []
for number, files in enumerate(rounds):
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    config = get_invoke_config("code-graph-%d" % number)
    config["recursion_limit"] = 200
    final = create_flow_graph(hook_mode=True).invoke(
        create_initial_state("", str(root), "tidy the project"), config=config
    )
    reports.append({k: final.get(k) for k in keys})
print("REPORT " + json.dumps(reports, default=str))
"""


def _run(tmp_path: Path, rounds: list, networkx: str = "installed") -> dict:
    """Run the compiled graph once per round on one git project without a remote.

    Args:
        tmp_path: Temporary directory.
        rounds: One mapping of file name to text per run, written before that run.
        networkx: "missing" hides the networkx package from the child process.

    Returns:
        dict: Per-run state, the project and home folders and the child's log.
    """
    project, home, library = tmp_path / "project", tmp_path / "home", tmp_path / "library"
    for folder in (project, home, library):
        folder.mkdir()
    (library / "ORCHESTRATION_TEMPLATE.md").write_text("# Template\n\nPlan the task.\n", encoding="utf-8")
    (library / "VERSION").write_text("1.0.0\n", encoding="utf-8")
    git = ["git", "-C", str(project), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    for command in (["init", "-q"], ["commit", "-q", "--allow-empty", "-m", "start"]):
        subprocess.run(git + command, check=True)

    plan = tmp_path / "rounds.json"
    plan.write_text(json.dumps(rounds), encoding="utf-8")

    env = {name: os.environ[name] for name in _PASSED_ON if name in os.environ}
    env.update(
        PATH=os.path.dirname(shutil.which("git")),
        HOME=str(home),
        USERPROFILE=str(home),
        SDLC_HOME=str(home),
        PYTHONPATH=os.pathsep.join([str(_ROOT), *filter(None, sys.path)]),
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
        CLAUDE_GLOBAL_LIB_PATH=str(library),
    )
    done = subprocess.run(
        [sys.executable, "-c", _GRAPH_SCRIPT, str(project), str(plan), networkx],
        cwd=project,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=170,
        stdin=subprocess.DEVNULL,
    )
    marked = [line for line in done.stdout.splitlines() if line.startswith("REPORT ")]
    assert marked, done.stderr[-4000:]
    return {
        "runs": json.loads(marked[0].split(" ", 1)[1]),
        "project": project,
        "home": home,
        "log": done.stderr + done.stdout,
    }


_CHAIN = {"a.py": "import b\n", "b.py": "import c\n", "c.py": "x = 1\n"}


def test_every_run_is_recomputed_and_nothing_is_written_into_the_project(tmp_path: Path) -> None:
    """A changed file set changes the graph; an unchanged one does not; a cycle only scores."""
    report = _run(tmp_path, [_CHAIN, {}, {"c.py": "import a\n", "d.py": "import a\n"}])
    first, same, grown = report["runs"]

    assert first["graph_metrics"]["total_nodes"] == 5
    assert first["graph_metrics"]["total_edges"] == 2
    assert first["graph_metrics"]["longest_path"] == 1
    assert first["graph_metrics"]["max_betweenness"] == 0
    assert same["graph_metrics"]["total_nodes"] == 5
    assert same["combined_complexity_score"] == first["combined_complexity_score"]
    assert grown["graph_metrics"]["total_nodes"] == 7
    assert grown["graph_metrics"]["total_edges"] == 4
    assert grown["graph_metrics"]["max_betweenness"] == 0
    assert isinstance(grown["step1_complexity_injected"], int)
    assert "cycle" not in grown["orchestration_prompt"].lower()

    assert not (report["project"] / ".claude-graph").exists()
    saved = list((report["home"] / "logs" / "sessions").glob("*/graph-analysis.json"))
    assert saved
    assert not list((report["home"] / "memory").rglob("graph-analysis.json"))
    assert "code graph unavailable" not in report["log"]
    assert "code graph is partial" not in report["log"]


def test_other_languages_are_scanned_and_skipped_files_are_counted(tmp_path: Path) -> None:
    """Kotlin and TSX count; egg-info is ignored; both caps are reported."""
    files = {"m%03d.kt" % i: "class C%d\n" % i for i in range(500)}
    files.update(
        {
            "view.tsx": "export const v = 1;\n",
            "big.rs": "//\n" * 40_000,
            "pkg.egg-info/gen.py": "import os\n",
        }
    )
    report = _run(tmp_path, [files])
    (run,) = report["runs"]

    assert run["graph_complexity_score"] >= 5
    assert run["graph_metrics"]["total_nodes"] == 500
    assert run["graph_metrics"]["total_edges"] == 0
    assert run["graph_metrics"]["skipped_over_size"] == 1
    assert run["graph_metrics"]["skipped_over_cap"] == 1
    assert "code graph is partial: 1 file(s) over 100KB and 1 file(s) over the 500-file cap" in report["log"]


@pytest.mark.parametrize(
    "files,networkx",
    [({"notes.md": "no source here\n"}, "installed"), (_CHAIN, "missing")],
    ids=["no-source-files", "no-networkx"],
)
def test_an_unavailable_graph_is_warned_and_the_simple_score_is_rescaled(
    tmp_path: Path, files: dict, networkx: str
) -> None:
    """Step 1 gets the simple score on the 1-25 scale, not a default of 5."""
    report = _run(tmp_path, [files], networkx)
    (run,) = report["runs"]
    expected = round(1 + (run["complexity_score"] - 1) * 24 / 9)

    assert run["graph_complexity_score"] is None
    assert run["combined_complexity_score"] == expected
    assert run["step1_complexity_injected"] == expected
    assert "%d/25" % expected in run["orchestration_prompt"]
    assert "code graph unavailable" in report["log"]
    assert "rescaled to %d/25" % expected in report["log"]


def test_the_documents_say_report_only(tmp_path: Path) -> None:
    """Policy and README promise no cycle detection, coupling report or block."""
    policy = (_ROOT / "policies" / "code-graph-analysis-policy.md").read_text(encoding="utf-8")
    readme = (_ROOT / "README.md").read_text(encoding="utf-8")
    promise = "no cycle detection, no coupling report, nothing blocked"

    assert promise in policy
    assert readme.count(promise) == 2
    assert "Afferent" not in readme and "afferent" not in readme
    assert "cyclomatic and cognitive" not in readme
