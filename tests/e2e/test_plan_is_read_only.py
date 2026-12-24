"""The ``plan`` command changes nothing, and failed tracking is reported as failed.

Each test runs ``scripts/3-level-flow.py`` in a child process, so the real
compiled graph does the work. Only the GitHub and Jira clients and the issue
title generator are replaced, at their module boundary, so nothing calls a
network or a model and no credential is passed on.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.e2e

_ROOT = Path(__file__).resolve().parents[2]
_FLOW = _ROOT / "scripts" / "3-level-flow.py"
_BS = chr(92)
_BOM = bytes((0xEF, 0xBB, 0xBF))
_PASSED_ON = ("SYSTEMROOT", "TEMP", "TMP")

_LAUNCHER = """
import os, runpy, sys

from sdlc_engine.integrations.jira import lifecycle as jira
from sdlc_engine.nodes import issue_and_branch_implementation as issues


def record(name):
    with open(os.environ["FAKE_CALLS"], "a", encoding="utf-8") as handle:
        handle.write(name + chr(10))


def reply(name, **ok):
    record(name)
    if os.environ["FAKE_FAILS"] == name:
        return {"success": False, "error": "tracker refused " + name}
    return dict(success=True, **ok)


class GitHub:
    def __init__(self, **kwargs):
        pass

    def step2_create_issue(self, **kwargs):
        return reply("issue", issue_number=7, issue_url="u")

    def step3_create_branch(self, **kwargs):
        return reply("branch", branch_name="task/issue-7")


class Jira:
    def step2_create_jira_issue(self, **kwargs):
        return reply("jira", jira_issue_key="P-1", jira_issue_url="u")


issues.Level3GitHubWorkflow = GitHub
issues._generate_issue_title = lambda *args: "title"
jira.Level3JiraWorkflow = Jira
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def _git(project: Path, *args: str) -> str:
    """Run git in the project and return its output.

    Args:
        project: Repository folder.
        args: Git arguments.

    Returns:
        str: Standard output.
    """
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    done = subprocess.run(["git", *identity, *args], cwd=project, capture_output=True, text=True, check=True)
    return done.stdout


def _snapshot(project: Path) -> tuple:
    """Capture every file, ref and status line of the project.

    Args:
        project: Repository folder.

    Returns:
        tuple: File contents by name, refs, and status including ignored files.
    """
    files = {
        path.relative_to(project).as_posix(): path.read_bytes()
        for path in project.rglob("*")
        if path.is_file() and ".git" not in path.relative_to(project).parts
    }
    return (
        files,
        _git(project, "for-each-ref"),
        _git(project, "status", "--porcelain", "--ignored"),
    )


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """Create a committed repository with two problems Level 0 can auto-fix.

    Args:
        tmp_path: Temporary directory.

    Returns:
        Path: Repository folder with no remote.
    """
    folder = tmp_path / "project"
    folder.mkdir()
    (folder / "bom.py").write_bytes(_BOM + b"x = 1\n")
    (folder / "comment.py").write_text("# see C:" + _BS + "Users" + _BS + "a\ny = 2\n", encoding="utf-8")
    _git(folder, "init", "-q")
    _git(folder, "add", "-A")
    _git(folder, "commit", "-qm", "init")
    return folder


def _run(tmp_path: Path, project: Path, command: str, fails: str = "") -> tuple:
    """Run the entry point with fake trackers.

    Args:
        tmp_path: Temporary directory holding home, library and call log.
        project: Project the pipeline works on.
        command: Value declared with ``--invoked-by=``.
        fails: Name of the tracker call that fails, or empty for none.

    Returns:
        tuple: Standard error of the run and the tracker calls made.
    """
    home, library, calls = tmp_path / "home", tmp_path / "library", tmp_path / "calls.txt"
    home.mkdir()
    library.mkdir()
    (library / "ORCHESTRATION_TEMPLATE.md").write_text("# Template\n\nPlan the task.\n", encoding="utf-8")
    (library / "VERSION").write_text("1.0.0\n", encoding="utf-8")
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
        CLAUDE_HOOK_MODE="0" if command == "plan" else "1",
        ENABLE_JIRA="1",
        FAKE_CALLS=str(calls),
        FAKE_FAILS=fails,
    )
    argv = [
        sys.executable,
        "-c",
        _LAUNCHER,
        str(_FLOW),
        f"--invoked-by={command}",
        "--message=Design a payment reconciliation service",
        f"--project={project}",
    ]
    done = subprocess.run(
        argv,
        cwd=project,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=150,
        stdin=subprocess.DEVNULL,
    )
    assert done.returncode == 0, done.stderr[-4000:]
    return done.stderr, calls.read_text(encoding="utf-8").split() if calls.exists() else []


def test_plan_without_dry_run_changes_nothing(tmp_path: Path, project: Path) -> None:
    """A plan run creates no issue, ticket or branch and leaves every file alone.

    Args:
        tmp_path: Temporary directory.
        project: Repository with auto-fixable problems.
    """
    before = _snapshot(project)
    log, calls = _run(tmp_path, project, "plan")
    assert calls == []
    assert _snapshot(project) == before
    assert "GitHub Issue Creation - SKIPPED (dry-run)" in log
    assert "Branch Creation - SKIPPED (dry-run)" in log
    assert "[STEP 04]" not in log
    assert "nothing was auto-fixed" in log


def test_other_commands_still_track_and_auto_fix(tmp_path: Path, project: Path) -> None:
    """Outside ``plan`` the trackers are called, report OK, and Level 0 repairs.

    Args:
        tmp_path: Temporary directory.
        project: Repository with auto-fixable problems.
    """
    log, calls = _run(tmp_path, project, "run-pipeline")
    assert calls == ["issue", "jira", "branch"]
    assert "GitHub Issue Creation - OK" in log
    assert "Branch Creation - OK" in log
    assert not (project / "bom.py").read_bytes().startswith(_BOM)
    assert "nothing was auto-fixed" not in log


@pytest.mark.parametrize(
    "fails, label",
    [("issue", "GitHub Issue Creation"), ("branch", "Branch Creation")],
)
def test_failed_creation_is_reported_as_error(tmp_path: Path, project: Path, fails: str, label: str) -> None:
    """A tracker that refuses is reported as ERROR with its reason.

    Args:
        tmp_path: Temporary directory.
        project: Repository folder.
        fails: Tracker call that fails.
        label: Step name in the log.
    """
    log, calls = _run(tmp_path, project, "run-pipeline", fails=fails)
    assert fails in calls
    assert f"{label} - ERROR" in log
    assert f"{label} - OK" not in log
    assert "tracker refused " + fails in log
