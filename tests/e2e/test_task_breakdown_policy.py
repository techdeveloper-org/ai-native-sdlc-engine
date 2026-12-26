"""E2E tests for policy #16: the engine creates no tasks; template tasks become the checklist.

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
_HEADING = "## Implementation Checklist"

_LAUNCHER = """
import json, os, runpy, sys

from sdlc_engine.context import flow_trace_converter as trace
from sdlc_engine.nodes import closure_docs_summary_implementation as closure
from sdlc_engine.nodes import implementation_and_review_implementation as impl
from sdlc_engine.nodes import issue_and_branch_implementation as issues

seen = {}


class GitHub:
    def __init__(self, **kwargs):
        pass

    def step2_create_issue(self, **kwargs):
        seen["body"] = kwargs["description"]
        return {"success": True, "issue_number": 7, "issue_url": "u"}

    def step3_create_branch(self, **kwargs):
        return {"success": True, "branch_name": "task/issue-7"}

    def step5_create_pull_request(self, **kwargs):
        return {"success": True, "pr_number": 1, "pr_url": "u", "merged": True}

    def step6_close_issue(self, **kwargs):
        return {"success": True}


write = trace.write_flow_trace_json


def record(state, *args, **kwargs):
    seen["tasks"] = state.get("step1_tasks")
    seen["task_count"] = state.get("step1_task_count")
    with open(os.environ["FAKE_SEEN"], "w", encoding="utf-8") as handle:
        json.dump(seen, handle)
    return write(state, *args, **kwargs)


trace.write_flow_trace_json = record
closure.run_supervised = lambda *args, **kwargs: type("Done", (), {"returncode": 1})()
for module in (issues, impl, closure):
    module.Level3GitHubWorkflow = GitHub
issues._generate_issue_title = lambda *args: "title"
impl.llm_call = lambda **kwargs: "Nothing needs to change."
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def _run(tmp_path: Path, tasks: list | None = None) -> tuple:
    """Run Steps 0-8 on a throwaway repository with no remote.

    Args:
        tmp_path: Temporary directory holding home, library and project.
        tasks: Task entries for an orchestration template; None runs without one.

    Returns:
        tuple: What the launcher recorded, and the folders holding run output.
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
    )
    argv = [
        sys.executable,
        "-c",
        _LAUNCHER,
        str(_FLOW),
        "--invoked-by=run-pipeline",
        "--message=build a payment webhook",
        f"--project={project}",
    ]
    if tasks is not None:
        template = tmp_path / "template.json"
        fields = {"task_type": "feature", "complexity": 4, "skill": "known-skill", "agent": "known-agent"}
        template.write_text(json.dumps({**fields, "tasks": tasks}), encoding="utf-8")
        argv.append(f"--orchestration-template={template}")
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
    seen = json.loads((tmp_path / "seen.json").read_text(encoding="utf-8"))
    return seen, (home, project)


def _checklist(body: str) -> list:
    """Return the non-blank lines of the checklist section of an issue body."""
    section = body.split(_HEADING, 1)[1].split("\n---", 1)[0]
    return [line for line in section.splitlines() if line.strip()]


def test_no_tasks_are_created_without_a_template(tmp_path: Path) -> None:
    """A normal run has an empty task list, no checklist, no task file and a placeholder count."""
    seen, folders = _run(tmp_path)

    assert not (seen["tasks"] or {}).get("tasks")
    assert seen["task_count"] == 1
    assert _HEADING not in seen["body"]
    names = {path.name for folder in folders for path in folder.rglob("*")}
    assert not names & {"task.md", "task-breakdown.json"}


def test_template_tasks_are_labelled_and_the_cut_is_announced(tmp_path: Path) -> None:
    """Each entry falls back to name, title or id; empty ones are skipped; the rest are counted."""
    tasks = [
        {"id": "T1", "description": "Validate the DTO"},
        {"id": "T2", "name": "Verify the HMAC"},
        {"id": "T3", "title": "Persist the event"},
        {"id": "T4", "description": "  "},
        {},
        "",
        {"priority": "high"},
        "Emit the audit event",
    ] + [{"name": f"Extra {number}"} for number in range(1, 9)]

    seen, _ = _run(tmp_path, tasks)

    shown = ["Validate the DTO", "Verify the HMAC", "Persist the event", "T4", "Emit the audit event"]
    shown += [f"Extra {number}" for number in range(1, 6)]
    assert _checklist(seen["body"]) == [f"- [ ] {label}" for label in shown] + ["3 more not shown."]
    assert seen["task_count"] == len(tasks)


def test_ten_tasks_carry_no_cut_notice(tmp_path: Path) -> None:
    """A list that fits is shown whole with nothing said to be missing."""
    seen, _ = _run(tmp_path, [{"name": f"Task {number}"} for number in range(10)])

    assert _checklist(seen["body"]) == [f"- [ ] Task {number}" for number in range(10)]
    assert "more not shown" not in seen["body"]


def test_only_empty_tasks_give_no_checklist(tmp_path: Path) -> None:
    """Entries with no label at all leave no empty heading or box."""
    seen, _ = _run(tmp_path, [{}, ""])

    assert _HEADING not in seen["body"]
    assert "- [ ]" not in seen["body"]


def test_documents_and_the_plan_command_promise_no_breakdown() -> None:
    """Policy, README, plan command and related documents claim no task creation."""
    read = {
        name: (_ROOT / name).read_text(encoding="utf-8")
        for name in (
            "README.md",
            "plugin/commands/plan.md",
            "policies/automatic-task-breakdown-policy.md",
            "policies/parallel-execution-policy.md",
            "policies/pr-code-review-policy.md",
        )
    }
    policy = read["policies/automatic-task-breakdown-policy.md"]
    rows = [line for line in read["README.md"].splitlines() if "automatic-task-breakdown-policy.md" in line]

    assert "Guidance, not enforced" in policy
    assert not any(word in policy for word in ("MANDATORY", "```python", "~/.claude/memory"))
    assert len(rows) == 2
    assert all("not enforced" in row for row in rows)
    assert not any("acceptance criteria" in row or "task.md" in row for row in rows)
    stage = [line for line in read["README.md"].splitlines() if line.startswith("| **Stage 3 (Level 2, Step 1)**")]
    assert len(stage) == 1
    assert "task.md" not in stage[0] and "subtasks" not in stage[0]
    flow = (_ROOT / "docs" / "architecture" / "policies-and-scripts-execution-flow.md").read_text(encoding="utf-8")
    assert "Step 1: Task Breakdown (guidance only, nothing runs)" in flow
    assert "task-auto-tracker" not in flow
    stale = ("Break into tasks", "Check TaskCreate called (Step 1)", "Verify task,", "task completed")
    stale += ("Task not tracked", "3 tasks, 5 commits", "Step 1 (Task): 2 scripts")
    assert [claim for claim in stale if claim in flow] == []
    sections = {part.split(" ", 1)[0]: part.split("```", 1)[0] for part in flow.split("### **")[1:]}
    for hook in ("PreToolUse", "PostToolUse"):
        assert "Not registered since v2.0.0" in sections[hook], hook
    assert "Not registered" not in sections["Stop"]
    assert "TODO Decomposition -> Execution" not in (_ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    assert "decompose" not in read["plugin/commands/plan.md"].lower()
    assert "Analyse and decompose" not in read["README.md"]
    assert "Creates tasks for parallelization" not in read["policies/parallel-execution-policy.md"]
    assert "Detects tech_stack, task_description" not in read["policies/pr-code-review-policy.md"]


def test_the_task_analyzer_has_no_caller_and_says_so() -> None:
    """The docstring matches the source: no other engine file names the analyzer."""
    analyzer = _ROOT / "sdlc_engine" / "nodes" / "architecture" / "01-task-breakdown" / "task_auto_analyzer.py"
    text = analyzer.read_text(encoding="utf-8")
    callers = [
        path
        for folder in ("sdlc_engine", "scripts", "hooks", "plugin")
        for path in (_ROOT / folder).rglob("*.py")
        if path != analyzer and "task_auto_analyzer" in path.read_text(encoding="utf-8", errors="replace")
    ]

    assert callers == []
    assert "Nothing in the engine calls this file" in text
    assert "Invoked by:" not in text
