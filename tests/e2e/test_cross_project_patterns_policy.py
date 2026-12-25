"""E2E tests for policy #12: what cross-project pattern detection really does.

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
_DETECTOR = _ROOT / "sdlc_engine" / "context" / "architecture" / "pattern_detector.py"
_PASSED_ON = ("SYSTEMROOT", "TEMP", "TMP")

_GRAPH_SCRIPT = """
import json, sys
from pathlib import Path

root = Path(sys.argv[1])
rounds = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))

import sdlc_engine.context.context_loader as loader
import sdlc_engine.nodes.issue_and_branch_wrapper as issues

issues.step2_github_issue_creation = lambda state: {"step2_issue_id": "1", "step2_issue_created": True}
issues.step3_branch_creation = lambda state: {"step3_branch_name": "f", "step3_branch_created": True}

calls = []
load_script = loader._load_architecture_script


def counting(name):
    module = load_script(name)
    if name == "pattern_detector.py":
        detect = module.detect_patterns
        module.detect_patterns = lambda project: calls.append(str(project)) or detect(project)
    return module


loader._load_architecture_script = counting

from sdlc_engine.pipeline.checkpointer import get_invoke_config
from sdlc_engine.pipeline.orchestrator import create_flow_graph, create_initial_state

keys = (
    "patterns_detected",
    "pattern_metadata",
    "pattern_detection_available",
    "context_cache_hit",
    "orchestration_prompt",
)
reports = []
for number, files in enumerate(rounds):
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    before = len(calls)
    config = get_invoke_config("patterns-%d" % number)
    config["recursion_limit"] = 200
    final = create_flow_graph(hook_mode=True).invoke(
        create_initial_state("", str(root), "add token login"), config=config
    )
    report = {k: final.get(k) for k in keys}
    report["detector_calls"] = len(calls) - before
    reports.append(report)
print("REPORT " + json.dumps(reports, default=str))
"""


def _write(folder: Path, files: dict) -> None:
    """Write a mapping of relative file name to text under folder."""
    for name, text in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(text, encoding="utf-8")


def _run(tmp_path: Path, rounds: list) -> list:
    """Run the compiled graph once per round on one git project with a sibling.

    Args:
        tmp_path: Temporary directory.
        rounds: One mapping of file name to text per run, written before that run.

    Returns:
        list: Per-run state values and detector call count.
    """
    project, home, library = tmp_path / "work" / "project", tmp_path / "home", tmp_path / "library"
    for folder in (project, home, library):
        folder.mkdir(parents=True)
    _write(
        tmp_path / "work" / "zz-sibling",
        {"package.json": '{"dependencies": {"react": "18"}}', "Jenkinsfile": "// ZZSIBLINGCODE\n"},
    )
    _write(library, {"ORCHESTRATION_TEMPLATE.md": "# Template\n\nPlan the task.\n", "VERSION": "1.0.0\n"})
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
        [sys.executable, "-c", _GRAPH_SCRIPT, str(project), str(plan)],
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
    return json.loads(marked[0].split(" ", 1)[1])


def test_names_are_reported_on_a_cache_miss_and_a_hit_and_reach_no_prompt(tmp_path: Path) -> None:
    """One detector call per run; the hit sees a changed manifest; siblings are not read."""
    first_files = {
        "README.md": "# Demo\n",
        "requirements.txt": "Flask==3.0\nPyJWT==2.8\ndjango-redis==5\n",
        "deploy/app.yaml": "apiVersion: apps/v1\nkind: Deployment\n",
    }
    first, second = _run(tmp_path, [first_files, {"requirements.txt": "fastapi\n"}])

    assert first["patterns_detected"] == ["django", "flask", "jwt", "kubernetes", "python", "redis"]
    assert first["pattern_metadata"] == {
        "categories": {
            "framework": ["django", "flask"],
            "authentication": ["jwt"],
            "devops": ["kubernetes"],
            "language": ["python"],
            "database": ["redis"],
        },
        "pattern_count": 6,
    }
    assert not first["context_cache_hit"]
    assert second["context_cache_hit"]
    assert second["patterns_detected"] == ["fastapi", "kubernetes", "python"]
    assert second["pattern_metadata"]["pattern_count"] == 3
    for run in (first, second):
        assert run["pattern_detection_available"] is True
        assert run["detector_calls"] == 1
        assert "ZZSIBLINGCODE" not in run["orchestration_prompt"]
        assert "patterns_detected" not in run["orchestration_prompt"]


def test_part_words_and_ordinary_yaml_are_not_reported(tmp_path: Path) -> None:
    """Part words and YAML that is not a manifest report nothing extra."""
    files = {
        "requirements.txt": "motorsport\nredistribution\n",
        "mkdocs.yml": "site_name: demo\n",
        "api.yaml": "apiVersion: 1\n",
        "config/app.yml": "options:\n  kind: Service\n  apiVersion: v1\n",
    }
    (run,) = _run(tmp_path, [files])

    assert run["patterns_detected"] == ["python"]


def test_packages_named_after_a_technology_are_still_reported(tmp_path: Path) -> None:
    """Package names that extend a technology word are listed by name."""
    files = {
        "requirements.txt": "oauth2client\npysqlite3-binary\nrediscluster\n",
        "package.json": '{"dependencies": {"oauth2orize": "1"}}',
    }
    first, second = _run(tmp_path, [files, {"requirements.txt": "\n"}])

    assert first["patterns_detected"] == ["javascript", "oauth", "python", "redis", "sqlite"]
    assert second["patterns_detected"] == ["javascript", "oauth", "python"]


def test_the_manual_command_lists_names_per_subfolder(tmp_path: Path) -> None:
    """--all-projects is the only reader of other projects, and only prints names."""
    _write(tmp_path, {"one/go.mod": "module one\n", "two/Jenkinsfile": "x\n", "empty/notes.txt": "x\n"})
    done = subprocess.run(
        [sys.executable, str(_DETECTOR), str(tmp_path), "--all-projects", "--json"],
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    )

    assert json.loads(done.stdout) == {"one": ["go"], "two": ["jenkins"]}


def test_the_changelog_keeps_each_release_under_its_own_heading() -> None:
    """The 2.7.14 notes do not swallow the 2.7.13 release."""
    changelog = (_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    released = changelog.split("## [2.7.14]", 1)[1].split("## [2.7.12]", 1)[0]
    newer, older = released.split("## [2.7.13] - 2026-12-25")

    assert newer.count("### Fixed") == 1
    assert "#401" not in newer
    assert "#401" in older


def test_the_documents_say_report_only() -> None:
    """Policy and README promise no sibling scan, snippets or applied patterns."""
    policy = (_ROOT / "policies" / "cross-project-patterns-policy.md").read_text(encoding="utf-8")
    readme = (_ROOT / "README.md").read_text(encoding="utf-8")

    assert "nothing uses them" in policy
    assert "~/.claude" not in policy
    assert readme.count("Sibling repositories are not scanned.") == 2
    for promise in ("Proven pattern snippets", "pattern alignment", "Automatically applies the organization"):
        assert promise not in readme
