"""E2E tests for policy #13: no script is mapped or resolved from task intent.

The compiled graph runs in its own process with a throwaway home, offline; GitHub
issue and branch creation are replaced by local fakes.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.e2e

_ROOT = Path(__file__).resolve().parents[2]
_POLICY = _ROOT / "policies" / "architecture-script-mapping-policy.md"
_PASSED_ON = ("SYSTEMROOT", "TEMP", "TMP")
_PROMPT_SCRIPT = "sdlc_engine/nodes/architecture/prompt_gen_expert_caller.py"
_LEVEL1_FOLDER = "sdlc_engine/context/architecture"
_SCRIPT_FOLDERS = (
    "scripts/architecture",
    "sdlc_engine/nodes/architecture",
    _LEVEL1_FOLDER,
)

_GRAPH_SCRIPT = """
import json, sys

root, task = sys.argv[1], sys.argv[2]

import sdlc_engine.nodes.helpers as helpers
import sdlc_engine.nodes.issue_and_branch_wrapper as issues

issues.step2_github_issue_creation = lambda state: {"step2_issue_id": "1", "step2_issue_created": True}
issues.step3_branch_creation = lambda state: {"step3_branch_name": "f", "step3_branch_created": True}

requested, spawned, loaded = [], [], []
call = helpers.call_execution_script


def recording(name, *args, **kwargs):
    requested.append(name)
    return call(name, *args, **kwargs)


helpers.call_execution_script = recording


def audit(event, args):
    if event == "subprocess.Popen":
        command = args[1]
        spawned.append(command if isinstance(command, str) else " ".join(map(str, command)))
    elif event == "exec":
        path = getattr(args[0], "co_filename", "").replace("\\\\", "/")
        if "/sdlc_engine/context/architecture/" in path:
            loaded.append(path.rsplit("/", 1)[1])


sys.addaudithook(audit)

from sdlc_engine.pipeline.checkpointer import get_invoke_config
from sdlc_engine.pipeline.orchestrator import create_flow_graph, create_initial_state

config = get_invoke_config("mapping")
config["recursion_limit"] = 200
final = create_flow_graph(hook_mode=True).invoke(create_initial_state("", root, task), config=config)
report = {"requested": requested, "spawned": spawned, "loaded": loaded}
report["prompt"] = final.get("orchestration_prompt")
print("REPORT " + json.dumps(report, default=str))
"""


def _run(tmp_path: Path, task: str) -> dict:
    """Run the compiled graph once on a small git project.

    Args:
        tmp_path: Temporary directory.
        task: Task text given to the pipeline.

    Returns:
        dict: Script names requested, commands started, Level 1 scripts executed
        in process and the prompt.
    """
    project, home, library = (
        tmp_path / "project",
        tmp_path / "home",
        tmp_path / "library",
    )
    for folder in (project, home, library):
        folder.mkdir(parents=True)
    (project / "pom.xml").write_text(
        "<project><artifactId>flyway-core</artifactId></project>\n", encoding="utf-8"
    )
    (project / "openapi.yaml").write_text("openapi: 3.0.0\n", encoding="utf-8")
    (library / "ORCHESTRATION_TEMPLATE.md").write_text(
        "# Template\n\nPlan the task.\n", encoding="utf-8"
    )
    (library / "VERSION").write_text("1.0.0\n", encoding="utf-8")
    git = [
        "git",
        "-C",
        str(project),
        "-c",
        "user.name=t",
        "-c",
        "user.email=t@example.invalid",
    ]
    for command in (["init", "-q"], ["commit", "-q", "--allow-empty", "-m", "start"]):
        subprocess.run(git + command, check=True)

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
        [sys.executable, "-c", _GRAPH_SCRIPT, str(project), task],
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


def _listed_as_run() -> set:
    """Return the Level 1 script names the policy says the pipeline runs."""
    policy = _POLICY.read_text(encoding="utf-8")
    section = policy.split("## What the pipeline runs", 1)[1].split("\n## ", 1)[0]
    return set(re.findall(r"^\| `%s/([\w-]+\.py)` \|" % _LEVEL1_FOLDER, section, re.M))


def _engine_scripts(commands: list) -> list:
    """Return the file names of the engine's Python scripts among the commands."""
    names = []
    for command in commands:
        names += re.findall(r"([\w-]+\.py)\b", command.split("--task-description")[0])
    return names


@pytest.mark.parametrize(
    "task",
    [
        "add a Flyway and Liquibase schema migration and regenerate the OpenAPI client",
        "rename a button label",
    ],
)
def test_step1_runs_the_prompt_script_and_no_script_chosen_by_intent(
    tmp_path: Path, task: str
) -> None:
    """A migration task runs the same scripts as any other task.

    The Level 1 scripts loaded in process must be the ones the policy lists as
    run; the manual monitor must not be among them.
    """
    report = _run(tmp_path, task)

    assert report["requested"] == ["prompt_gen_expert_caller"]
    assert _engine_scripts(report["spawned"]) == ["prompt_gen_expert_caller.py"]
    assert task in report["prompt"]
    assert set(report["loaded"]) == {
        "pattern_detector.py",
        "session_pruner.py",
        "preference_tracker.py",
    }
    assert set(report["loaded"]) == _listed_as_run()
    assert "context_monitor.py" not in report["loaded"]


def test_the_inventory_names_every_script_and_only_files_that_exist() -> None:
    """The policy lists each file in the script folders and no missing path."""
    policy = _POLICY.read_text(encoding="utf-8")
    named = re.findall(
        r"`((?:scripts|sdlc_engine|hooks|policies)/[\w./-]+\.(?:py|json))`", policy
    )
    present = {
        path.relative_to(_ROOT).as_posix()
        for folder in _SCRIPT_FOLDERS
        for path in (_ROOT / folder).rglob("*")
        if path.suffix in (".py", ".json")
    }

    assert [path for path in named if not (_ROOT / path).is_file()] == []
    assert sorted(present - set(named)) == []
    assert _PROMPT_SCRIPT in named


def test_the_policy_claims_no_mapping() -> None:
    """The policy is reference only and drops the stale names."""
    policy = _POLICY.read_text(encoding="utf-8")

    assert "Reference only (not enforced)" in policy
    assert "No intent-to-script mapping exists." in policy
    for stale in (
        "langgraph_engine",
        "standards-loader",
        "auto-plan-mode-suggester",
        "Total Architecture Scripts",
    ):
        assert stale not in policy


def test_both_readme_rows_promise_no_script() -> None:
    """Row 13 keeps its number, and neither row claims a resolved script."""
    readme = (_ROOT / "README.md").read_text(encoding="utf-8")
    rows = [
        line
        for line in readme.splitlines()
        if "[`policies/architecture-script-mapping-policy.md`]" in line
    ]

    assert len(rows) == 2
    assert rows[0].startswith("| **13** |")
    assert rows[0].rstrip().endswith("| None |")
    for row in rows:
        assert "Reference only (not enforced)" in row
        assert "o script is mapped or resolved from task intent" in row
    assert "flyway_migrate" not in readme
