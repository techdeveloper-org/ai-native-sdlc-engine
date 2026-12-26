"""E2E tests for policy #15: task and phase breakdown is advice, not a gate.

The pipeline entry point runs the real compiled graph in full mode in a child
process. Only the model call and the GitHub client are replaced, at their module
boundary, so nothing calls a network or a model and no credential is passed on.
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
_FLOW = _ROOT / "scripts" / "3-level-flow.py"
_PASSED_ON = ("SYSTEMROOT", "TEMP", "TMP")
_FAILED = "WARNING: Step 4 (implementation) failed"

_LAUNCHER = """
import json, os, runpy, sys

from sdlc_engine.context import flow_trace_converter as trace
from sdlc_engine.nodes import closure_docs_summary_implementation as closure
from sdlc_engine.nodes import implementation_and_review_implementation as impl
from sdlc_engine.nodes import issue_and_branch_implementation as issues

seen = {"auto_merge": []}


class GitHub:
    def __init__(self, **kwargs):
        pass

    def step2_create_issue(self, **kwargs):
        return {"success": True, "issue_number": 7, "issue_url": "u"}

    def step3_create_branch(self, **kwargs):
        return {"success": True, "branch_name": "task/issue-7"}

    def step5_create_pull_request(self, **kwargs):
        seen["auto_merge"].append(kwargs["auto_merge"])
        if os.environ.get("FAKE_PR_FAILS"):
            return {"success": False, "error": "no PR"}
        return {"success": True, "pr_number": 1, "pr_url": "u", "merged": True}

    def step6_close_issue(self, **kwargs):
        return {"success": True}


write = trace.write_flow_trace_json


def record(state, *args, **kwargs):
    seen["step4"] = state.get("step4_status")
    seen["issues"] = state.get("step5_review_issues")
    with open(os.environ["FAKE_SEEN"], "w", encoding="utf-8") as handle:
        json.dump(seen, handle)
    return write(state, *args, **kwargs)


trace.write_flow_trace_json = record
closure.run_supervised = lambda *args, **kwargs: type("Done", (), {"returncode": 1})()
for module in (issues, impl, closure):
    module.Level3GitHubWorkflow = GitHub
issues._generate_issue_title = lambda *args: "title"
impl.llm_call = lambda **kwargs: os.environ.get("FAKE_REPLY") or None
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def _run(tmp_path: Path, reply: str, *flags: str, pr_fails: bool = False) -> tuple:
    """Run Steps 0-8 on a throwaway repository with no remote.

    Args:
        tmp_path: Temporary directory holding home, library and project.
        reply: Model reply for Step 4; empty makes Step 4 fail.
        flags: Extra command line flags for the entry point.
        pr_fails: Make the pull request call in Step 5 report failure.

    Returns:
        tuple: What the launcher recorded, and the final summary text.
    """
    home, library, project = tmp_path / "home", tmp_path / "library", tmp_path / "project"
    for folder in (home, library, project):
        folder.mkdir()
    (library / "ORCHESTRATION_TEMPLATE.md").write_text("# Template\n\nPlan the task.\n", encoding="utf-8")
    (library / "VERSION").write_text("1.0.0\n", encoding="utf-8")
    (project / "app.py").write_text("x = 1\n", encoding="utf-8")
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    for args in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "init"]):
        subprocess.run(["git", *identity, *args], cwd=project, check=True, capture_output=True)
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
        CLAUDE_HOOK_MODE="0",
        FAKE_SEEN=str(tmp_path / "seen.json"),
        FAKE_REPLY=reply,
        FAKE_PR_FAILS="1" if pr_fails else "",
    )
    argv = [
        sys.executable,
        "-c",
        _LAUNCHER,
        str(_FLOW),
        "--invoked-by=run-pipeline",
        "--message=add an audit export",
        f"--project={project}",
        *flags,
    ]
    done = subprocess.run(
        argv,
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
    summaries = list(home.rglob("execution-summary.txt"))
    assert summaries, done.stderr[-4000:]
    seen = json.loads((tmp_path / "seen.json").read_text(encoding="utf-8"))
    return seen, "\n".join(path.read_text(encoding="utf-8") for path in summaries)


def test_a_failed_step_4_is_warned_about_and_nothing_is_blocked(tmp_path: Path) -> None:
    """Step 5 still requests an auto-merged PR, and review and summary say why to doubt it."""
    seen, summary = _run(tmp_path, "")

    assert seen["step4"] == "ERROR"
    assert seen["auto_merge"] == [True]
    assert any(issue.startswith(_FAILED) for issue in seen["issues"])
    assert "WARNING: Step 4 (implementation) failed" in summary
    assert summary.startswith("Pipeline: FAILED | Task: ")
    assert "  Status: FAILED" in summary


def test_a_failure_outside_step_4_is_not_reported_as_completed(tmp_path: Path) -> None:
    """A failed pull request leaves the run verdict FAILED and names the step."""
    seen, summary = _run(tmp_path, "Nothing needs to change.", pr_fails=True)

    assert seen["step4"] != "ERROR"
    assert summary.startswith("Pipeline: FAILED | Task: ")
    assert "  WARNING: step5_status is ERROR" in summary
    assert "  Status: FAILED" in summary
    assert "COMPLETED" not in summary


def test_a_successful_step_4_is_not_warned_about(tmp_path: Path) -> None:
    """A run whose implementation succeeded carries no Step 4 warning."""
    seen, summary = _run(tmp_path, "Nothing needs to change.")

    assert seen["step4"] != "ERROR"
    assert seen["auto_merge"] == [True]
    assert not any(issue.startswith(_FAILED) for issue in seen["issues"] or [])
    assert "Step 4 (implementation) failed" not in summary
    assert summary.startswith("Pipeline: OK | Task: ")
    assert "  Status: OK" in summary
    assert "  WARNING:" not in summary


def test_a_dry_run_that_skips_step_4_is_not_called_a_failure(tmp_path: Path) -> None:
    """A full mode dry run skips Steps 4 and 5, so neither review nor summary reports a failure."""
    seen, summary = _run(tmp_path, "", "--dry-run")

    assert seen["step4"] == "DRY_RUN_SKIPPED"
    assert seen["auto_merge"] == []
    assert not any(issue.startswith(_FAILED) for issue in seen["issues"] or [])
    assert "Step 4 (implementation) failed" not in summary


def test_the_hook_dispatcher_cannot_block_on_the_pending_flags(monkeypatch: pytest.MonkeyPatch) -> None:
    """The documented dead check stays dead, while a two-argument policy still blocks."""
    monkeypatch.syspath_prepend(str(_ROOT / "hooks"))
    from pre_tool_enforcer import core

    monkeypatch.setattr(core, "get_current_session_id", lambda: "s1")
    monkeypatch.setattr(core, "find_session_flag", lambda *args: ("flag", {}))
    dead = [
        ("task_breakdown", core.check_task_breakdown_pending),
        ("skill_selection", core.check_skill_selection_pending),
    ]
    monkeypatch.setattr(core, "_BLOCKING_POLICIES", dead)

    blocks = core._evaluate_tool_call("Write", {}, {})[1]

    assert blocks == []
    monkeypatch.setattr(core, "_BLOCKING_POLICIES", [("working", lambda name, tool_input: (True, "no"))])
    assert core._evaluate_tool_call("Write", {}, {})[1] == ["no"]


def test_policy_and_readme_promise_no_gate() -> None:
    """The policy is advisory, and neither README row claims a block."""
    policy = (_ROOT / "policies" / "task-phase-enforcement-policy.md").read_text(encoding="utf-8")
    readme = (_ROOT / "README.md").read_text(encoding="utf-8")
    rows = [line for line in readme.splitlines() if "task-phase-enforcement-policy.md" in line]

    assert "**Enforcement level:** ADVISORY" in policy
    assert "BLOCKING" not in policy
    assert "check_merge_conflicts_bulletproof" in policy
    assert "#412" in policy
    assert len(rows) == 2
    assert not any("BLOCKING" in row or "STRICT PLAN MODE" in row or "Blocks the engine" in row for row in rows)
