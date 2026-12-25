"""E2E tests for policy #14: the routes that exist, and no decision engine.

The pipeline entry point runs the real compiled graph in its own process with a
throwaway home and a small local library, offline, in dry-run mode.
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
_PASSED_ON = ("SYSTEMROOT", "TEMP", "TMP")
_ENTRY_POINTS = (
    [str(_ROOT / "scripts" / "3-level-flow.py")],
    ["-m", "sdlc_engine.adapters.cli.main"],
)
_PATTERN = {
    "id": "pattern:91",
    "title": "Assembly & Boot Architecture Pipeline",
    "lead_domain": "domain:assembly-boot",
    "lead_agent": "agent:secure_boot_engineer",
}


def _library(root: Path) -> Path:
    """Write a library holding the boot pattern, one skill and one agent."""
    tree = "knowledge-graph/_orchestration-decision-tree"
    files = {
        "ORCHESTRATION_TEMPLATE.md": "# Template\n\nPlan the task.\n",
        "VERSION": "1.0.0\n",
        f"{tree}/patterns.json": json.dumps([_PATTERN]),
        f"{tree}/decision_branches.json": "[]",
        "knowledge-graph/assembly-boot/agents.json": json.dumps(
            [{"id": "secure-boot-engineer", "name": "secure-boot-engineer"}]
        ),
        "knowledge-graph/assembly-boot/relationships.json": "[]",
        "agents/secure-boot-engineer/agent.md": "# Secure boot engineer\n",
        "skills/known-skill/SKILL.md": "# Known skill\n",
    }
    for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return root


def _run(tmp_path: Path, entry: list, *args: str) -> subprocess.CompletedProcess:
    """Run one pipeline entry point as a dry run on an empty project.

    Args:
        tmp_path: Temporary directory.
        entry: Python arguments that start the entry point.
        *args: Further command line arguments.

    Returns:
        subprocess.CompletedProcess: The finished run with its output.
    """
    project, home = tmp_path / "project", tmp_path / "home"
    for folder in (project, home):
        folder.mkdir(parents=True, exist_ok=True)
    env = {name: os.environ[name] for name in _PASSED_ON if name in os.environ}
    env.update(
        PATH=os.path.dirname(shutil.which("git")),
        HOME=str(home),
        USERPROFILE=str(home),
        SDLC_HOME=str(home),
        PYTHONPATH=os.pathsep.join([str(_ROOT), *filter(None, sys.path)]),
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
        CLAUDE_GLOBAL_LIB_PATH=str(_library(tmp_path / "library")),
    )
    command = [sys.executable, *entry, "--invoked-by=run-pipeline", "--dry-run"]
    done = subprocess.run(
        [*command, f"--project={project}", *args],
        cwd=project,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=170,
        stdin=subprocess.DEVNULL,
    )
    assert done.returncode == 0, done.stderr[-4000:]
    return done


def _summary(done: subprocess.CompletedProcess) -> tuple:
    """Return the complexity and prompt path printed in the dry-run summary."""
    complexity = re.search(r"^Complexity: (.+)$", done.stdout, re.M)
    saved = re.search(r"^Prompt saved to: (.+)$", done.stdout, re.M)
    assert complexity and saved, done.stdout[-3000:] + done.stderr[-3000:]
    return complexity.group(1), saved.group(1)


def _warnings(done: subprocess.CompletedProcess) -> list:
    """Return the template warnings of a run."""
    return re.findall(r"^\[PRE-ANALYSIS\] WARNING: (.*template.*)$", done.stderr, re.M)


def _template(tmp_path: Path, **fields: object) -> str:
    """Write an orchestration template and return the option that selects it."""
    path = tmp_path / "template.json"
    path.write_text(json.dumps({"task_type": "Feature", **fields}), encoding="utf-8")
    return f"--orchestration-template={path}"


@pytest.mark.parametrize("entry", _ENTRY_POINTS, ids=["script", "module"])
def test_template_problems_are_warned_and_the_run_continues(tmp_path: Path, entry: list) -> None:
    """Complexity 25 becomes 10/10 and unknown names are warned about."""
    option = _template(
        tmp_path,
        complexity=25,
        skills=["known-skill", "made-up-skill"],
        agent="../made-up-agent",
        system_prompt="Do the work.",
    )

    done = _run(tmp_path, entry, "--message=add an audit export", option)

    complexity, saved = _summary(done)
    assert complexity == "10/10"
    assert Path(saved).read_text(encoding="utf-8") == "Do the work."
    assert _warnings(done) == [
        "template complexity 25 is outside 1-10; using 10",
        "template skill 'made-up-skill' not found in claude-global-library",
        "template agent '../made-up-agent' not found in claude-global-library",
    ]
    assert "skipping Step 0 and Step 1, going to Step 2" in done.stderr


def test_a_valid_template_is_not_warned_about(tmp_path: Path) -> None:
    """Known names and an in-range complexity produce no template warning."""
    option = _template(tmp_path, complexity=7, skill="known-skill", agent="secure-boot-engineer")

    done = _run(tmp_path, _ENTRY_POINTS[0], "--message=add an audit export", option)

    complexity, saved = _summary(done)
    assert complexity == "7/10"
    assert saved == "N/A"
    assert _warnings(done) == []


@pytest.mark.parametrize(
    ("task", "routed"),
    [
        ("add a Spring Boot endpoint for orders", False),
        ("add a spring-boot health check", False),
        ("write the secure boot loader for the board", True),
    ],
)
def test_the_prompt_is_saved_and_spring_boot_is_not_a_boot_task(tmp_path: Path, task: str, routed: bool) -> None:
    """The summary names the prompt file Step 1 wrote, with its routing result."""
    done = _run(tmp_path, _ENTRY_POINTS[0], f"--message={task}")

    complexity, saved = _summary(done)
    assert re.fullmatch(r"(?:10|[1-9])/10", complexity)
    prompt = Path(saved).read_text(encoding="utf-8")
    assert task in prompt
    assert ("Domain: assembly-boot | Pattern: pattern:91" in prompt) is routed
    assert ("No confident KG match" in prompt) is not routed


def test_help_names_the_steps_the_template_skips(tmp_path: Path) -> None:
    """--help does not claim that Steps 0-5 are skipped."""
    for entry in _ENTRY_POINTS:
        done = _run(tmp_path, entry, "--help")
        assert "(skips Step 0 and Step 1)" in done.stdout
        assert "Steps 0-5" not in done.stdout
