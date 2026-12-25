"""E2E tests for policy #10: what the call graph analysis reports and where it is used.

Graph tests run the real compiled graph in their own process with a throwaway
home, offline; the model and GitHub are replaced by local fakes. Parser and
coverage tests drive the real MCP server over stdio.
"""

from __future__ import annotations

import asyncio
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

_GRAPH_SCRIPT = """
import json, os, sys
from pathlib import Path

import sdlc_engine.nodes.implementation_and_review_implementation as impl
import sdlc_engine.nodes.issue_and_branch_wrapper as issues

root, edits, task = Path(sys.argv[1]), json.loads(sys.argv[2]), sys.argv[3]
prompts, pull_requests = [], []


def fake_llm(prompt, **kwargs):
    prompts.append(prompt)
    for name, text in edits.items():
        (root / name).write_text(text, encoding="utf-8")
    return "Done.\\nModified: core.py\\n"


class FakeGitHub:
    def __init__(self, *args, **kwargs):
        pass

    def step5_create_pull_request(self, **kwargs):
        pull_requests.append(kwargs)
        return {"success": True, "pr_number": 1, "pr_url": "local", "merged": True}


impl.llm_call = fake_llm
impl.Level3GitHubWorkflow = FakeGitHub
issues.step2_github_issue_creation = lambda state: {"step2_issue_id": "1", "step2_issue_created": True}
issues.step3_branch_creation = lambda state: {"step3_branch_name": "f", "step3_branch_created": True}

from sdlc_engine.pipeline.checkpointer import get_invoke_config
from sdlc_engine.pipeline.orchestrator import create_flow_graph, create_initial_state

config = get_invoke_config("callgraph-analysis-policy")
config["recursion_limit"] = 200
graph = create_flow_graph(hook_mode=False)
final = graph.invoke(create_initial_state("", str(root), task), config=config)
report = {
    "nodes": sorted(graph.get_graph().nodes),
    "prompts": prompts,
    "pull_requests": pull_requests,
    "state": {k: v for k, v in final.items() if k.startswith(("step0_", "step1_", "step5_"))},
}
print("REPORT " + json.dumps(report, default=str))
"""

_HELPER = "def helper(a):\n    return a\n"
_CALLERS = "from core import helper\n\n\n" + "\n\n".join(
    "def c%d():\n    return helper(%d)\n" % (i, i) for i in range(3)
)


def _env(home: Path) -> dict:
    """Build a minimal offline environment rooted in a throwaway home.

    Args:
        home: Home folder of the child process.

    Returns:
        dict: Environment variables for the child process.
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
        CLAUDE_HOOK_MODE="0",
    )
    return env


def _project(folder: Path, files: dict) -> Path:
    """Create a git project without a remote.

    Args:
        folder: Folder to create.
        files: Relative file name to text.

    Returns:
        Path: The project folder.
    """
    folder.mkdir(parents=True)
    for name, text in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(text, encoding="utf-8")
    git = ["git", "-C", str(folder), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    for command in (["init", "-q"], ["add", "."], ["commit", "-qm", "start"]):
        subprocess.run(git + command, check=True)
    return folder


_PROJECT = {"core.py": _HELPER, "use.py": _CALLERS, "tests/test_core.py": "from core import helper\n"}


def _graph(tmp_path: Path, edits: dict, task: str, files: dict = _PROJECT) -> dict:
    """Run the whole compiled graph on a small project.

    Args:
        tmp_path: Temporary directory.
        edits: File name to the text the fake model writes into it.
        task: Task text.
        files: Project files before the change.

    Returns:
        dict: Graph node names, prompts sent to the model and final step state.
    """
    project = _project(tmp_path / "project", files)
    library = tmp_path / "library"
    library.mkdir()
    (library / "ORCHESTRATION_TEMPLATE.md").write_text("# Template\n\nPlan the task.\n", encoding="utf-8")
    (library / "VERSION").write_text("1.0.0\n", encoding="utf-8")
    done = subprocess.run(
        [sys.executable, "-c", _GRAPH_SCRIPT, str(project), json.dumps(edits), task],
        cwd=project,
        env={**_env(tmp_path / "home"), "CLAUDE_GLOBAL_LIB_PATH": str(library)},
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=170,
        stdin=subprocess.DEVNULL,
    )
    marked = [line for line in done.stdout.splitlines() if line.startswith("REPORT ")]
    assert marked, done.stderr[-4000:]
    return {**json.loads(marked[0].split(" ", 1)[1]), "log": done.stderr}


def _analyze(tmp_path: Path, project: Path, files: list) -> dict:
    """Call analyze_project on the real MCP server over stdio.

    Args:
        tmp_path: Temporary directory.
        project: Project to analyze.
        files: Files about to change.

    Returns:
        dict: The impact part of the tool result.
    """
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(
        command=sys.executable,
        args=["-c", "from sdlc_engine.mcp.servers.sdlc.server import main; main()"],
        env=_env(tmp_path / "home"),
        cwd=str(tmp_path),
    )

    async def call() -> dict:
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool("analyze_project", {"project_root": str(project), "files": files})
                failed = getattr(result, "isError", None) or getattr(result, "is_error", False)
                assert not failed, result.content[0].text
                return json.loads(result.content[0].text)["impact"]

    return asyncio.run(asyncio.wait_for(call(), 150))


def test_renaming_a_called_method_is_warned_about_and_callers_reach_the_prompt(tmp_path: Path) -> None:
    """A task naming a file scopes the analysis, lists callers and reports a rename."""
    report = _graph(tmp_path, {"core.py": "def renamed(a):\n    return a\n"}, "change helper in core.py")
    state = report["state"]

    assert state["step1_target_files"] == ["core.py"]
    assert state["step1_call_graph_affected_methods_count"] == 1
    assert "step1_call_graph_risk_level" in state
    assert "core.py::helper <- use.py::c0, use.py::c1, use.py::c2" in report["prompts"][0]
    assert "resolve_edges" not in report["log"]

    (removed,) = state["step5_impact_review"]["removed_methods"]
    assert (removed["method"], removed["severity"], removed["callers"]) == ("core.py::helper", "CRITICAL", 3)
    issues = "\n".join(state["step5_review_issues"])
    assert "WARNING (CRITICAL): core.py::helper was removed or renamed" in issues
    assert "already merged" in issues
    assert state["step5_quality_gate"]["gates"]["breaking_changes"]["passed"] is True
    (pull_request,) = report["pull_requests"]
    assert "removed_methods" not in json.dumps(pull_request, default=str)
    assert "attaches call graph diffs" not in (_ROOT / "README.md").read_text(encoding="utf-8")
    assert "call-graph impact diffs" not in (_ROOT / "README.md").read_text(encoding="utf-8")


def test_an_unchanged_signature_and_an_unnamed_file_raise_nothing(tmp_path: Path) -> None:
    """Without a named file no caller list is added, and a safe edit is not flagged."""
    report = _graph(tmp_path, {"core.py": "def helper(a):\n    return a or 0\n"}, "tidy the helper")
    state = report["state"]

    assert "step1_target_files" not in state
    assert "CALLERS OF METHODS" not in report["prompts"][0]
    assert state["step5_impact_review"]["removed_methods"] == []
    assert state["step5_impact_review"]["breaking_changes"] == []
    assert "removed or renamed" not in "\n".join(state.get("step5_review_issues") or [])
    assert not any("callgraph_snapshot" in node for node in report["nodes"])
    assert not any(key.startswith("step0_callgraph") for key in state)
    diagram = (_ROOT / "uml" / "activity_diagram.md").read_text(encoding="utf-8")
    drawn = set(re.findall(r'\["([a-z0-9_]+)(?:<br/>[^"]*)?"\]', diagram))
    assert drawn == set(report["nodes"]) - {"__start__", "__end__"}


_SHARED_NAMES = {
    "core.py": "def helper(a):\n    return a\n\n\ndef unused(a):\n    return a\n",
    "o.py": "def helper(a):\n    return a\n\n\ndef unused(a):\n    return a\n",
    "use.py": "from core import helper\n\n\ndef c():\n    return helper(1)\n",
    "s.ts": (
        "export class S {\n  gone() {\n    return 1;\n  }\n  kept() {\n    return 2;\n  }\n}\n\n"
        "const svc = new S();\nsvc.gone();\nsvc.kept();\n"
    ),
}


def test_shared_names_are_possible_removals_and_dropped_module_calls_are_not_callers(tmp_path: Path) -> None:
    """An unbound call still warns; a call deleted with its method does not."""
    edits = {
        "core.py": "def other(a):\n    return a\n",
        "s.ts": "export class S {\n  other() {\n    return 3;\n  }\n}\n\nconst svc = new S();\nsvc.kept();\n",
    }
    report = _graph(tmp_path, edits, "tidy the helpers", _SHARED_NAMES)
    state = report["state"]

    removed = {
        m["method"]: (m["severity"], m["caller_names"]) for m in state["step5_impact_review"]["removed_methods"]
    }
    assert removed == {
        "core.py::helper": ("POSSIBLE", ["use.py::c"]),
        "s.ts::S.kept": ("CRITICAL", ["unknown"]),
    }
    issues = "\n".join(state["step5_review_issues"])
    assert "WARNING (POSSIBLE): core.py::helper was removed or renamed and may have had 1 caller(s)" in issues
    assert "S.gone" not in issues and "unused" not in issues


_EDITED = {
    "Svc.java": (
        "public class Svc {\n"
        "    public List<String> listAll() {\n        return null;\n    }\n\n"
        "    public int byId(int id) {\n        return id;\n    }\n}\n"
    ),
    "App.java": (
        "public class App {\n    private Svc svc;\n\n"
        "    public void run() {\n        svc.listAll();\n        svc.byId(1);\n    }\n}\n"
    ),
    "svc.ts": (
        "export class TsSvc {\n"
        "  tally(): Promise<number> {\n    return 1;\n  }\n"
        "  watch(x: number) {\n    return x;\n  }\n"
        "  gone() {\n    return 2;\n  }\n}\n"
    ),
    "app.ts": "export function run() {\n  svc.tally();\n  svc.watch(1);\n  svc.gone();\n}\n",
    "Svc.kt": "class KtSvc {\n    fun scale(a: Int): Int {\n        return a\n    }\n}\n",
    "App.kt": "fun go(): Int {\n    return svc.scale(1)\n}\n",
}


def test_definitions_the_regex_parsers_lose_are_not_reported_as_removed(tmp_path: Path) -> None:
    """Edits that hide a definition from the parser are UNRECOGNISED; a deletion stays CRITICAL."""
    edits = {
        "Svc.java": _EDITED["Svc.java"]
        .replace("List<String>", "Map<String, String>")
        .replace("byId(int id)", 'byId(@Named("id") int id)'),
        "svc.ts": _EDITED["svc.ts"]
        .replace("Promise<number>", "Promise<Map<string, number>>")
        .replace("watch(x: number)", "watch(x: number, done?: () => void)")
        .replace("  gone() {\n    return 2;\n  }\n", "  // gone() was here\n"),
    }
    edits["Svc.kt"] = _EDITED["Svc.kt"].replace("fun scale", "fun Int.scale")
    report = _graph(tmp_path, edits, "tidy the services", _EDITED)
    state = report["state"]

    removed = {m["method"]: m["severity"] for m in state["step5_impact_review"]["removed_methods"]}
    assert removed == {
        "Svc.java::Svc.listAll": "UNRECOGNISED",
        "Svc.java::Svc.byId": "UNRECOGNISED",
        "svc.ts::TsSvc.tally": "UNRECOGNISED",
        "svc.ts::TsSvc.watch": "UNRECOGNISED",
        "svc.ts::TsSvc.gone": "CRITICAL",
        "Svc.kt::KtSvc.scale": "UNRECOGNISED",
    }
    issues = "\n".join(state["step5_review_issues"])
    assert "WARNING (CRITICAL): svc.ts::TsSvc.gone was removed or renamed and had 1 caller(s)" in issues
    assert "WARNING (UNRECOGNISED): svc.ts::TsSvc.tally is no longer recognised" in issues
    assert "svc.ts::TsSvc.tally was removed" not in issues
    assert "WARNING: 1 more removed or unrecognised method(s)" in issues


_POLYGLOT = {
    "Svc.java": "public class Svc {\n    public int javaHelper(int a) {\n        return a;\n    }\n}\n",
    "App.java": (
        "public class App {\n    private Svc svc;\n\n"
        '    public int one() {\n        String s = "}";\n        return svc.javaHelper(1);\n    }\n\n'
        "    public int two() {\n        if (true) {\n        }\n        return svc.javaHelper(2);\n    }\n\n"
        "    // svc.javaHelper(3);\n"
        "    public int three() {\n        return 3;\n    }\n}\n"
    ),
    "svc.ts": "export class TsSvc {\n  tsHelper(a: number): number {\n    return a;\n  }\n}\n",
    "app.ts": (
        "export function alpha() {\n  return svc.tsHelper(1);\n}\n\n"
        "export const beta = () => svc.tsHelper(2);\n"
    ),
    "Svc.kt": "class KtSvc {\n    fun ktHelper(a: Int): Int {\n        return a\n    }\n}\n",
    "App.kt": "fun first(): Int {\n    return svc.ktHelper(1)\n}\n\nfun second(): Int = svc.ktHelper(2)\n",
}


def test_java_typescript_and_kotlin_callers_are_attributed_to_their_functions(tmp_path: Path) -> None:
    """Each calling function counts once; calls in comments do not count."""
    project = _project(tmp_path / "project", _POLYGLOT)

    impact = _analyze(tmp_path, project, ["Svc.java", "svc.ts", "Svc.kt"])

    callers = {m["fqn"]: m["top_callers"] for m in impact["affected_methods"]}
    assert callers["Svc.java::Svc.javaHelper"] == ["App.java::App.one", "App.java::App.two"]
    assert callers["svc.ts::TsSvc.tsHelper"] == ["app.ts::alpha", "app.ts::beta"]
    assert callers["Svc.kt::KtSvc.ktHelper"] == ["App.kt::first", "App.kt::second"]
    assert impact["edge_counts"]["total"] >= 6
    assert impact["totals"]["affected_methods"] == 3
    assert impact["skipped_files_count"] == 0


_REGEX_TS = {
    "svc.ts": (
        "export class Svc {\n  h(a) {\n    return a;\n  }\n  g() {\n    return 1;\n  }\n"
        "  n(a) {\n    return a;\n  }\n}\n"
    ),
    "app.ts": (
        "export function q(s) {\n  s.replace(/`/g, '');\n  return svc.h(s);\n}\n\n"
        "export const tag = `x`;\n\n"
        "export function r(s) {\n  s.replace(/\\/*$/, '');\n  return svc.h(s);\n}\n\n"
        "export function t(a, b) {\n  svc.g();\n  return a / b / 2; // svc.n(1)\n}\n\n"
        "/* svc.n(2) */\n"
    ),
}


def test_typescript_regular_expressions_do_not_hide_or_move_calls(tmp_path: Path) -> None:
    """Quotes and comment markers inside a regex are inert; real comments still are."""
    project = _project(tmp_path / "project", _REGEX_TS)

    impact = _analyze(tmp_path, project, ["svc.ts"])

    callers = {m["fqn"]: m["top_callers"] for m in impact["affected_methods"]}
    assert callers["svc.ts::Svc.h"] == ["app.ts::q", "app.ts::r"]
    assert callers["svc.ts::Svc.g"] == ["app.ts::t"]
    assert callers["svc.ts::Svc.n"] == []


def test_files_the_graph_cannot_read_are_listed(tmp_path: Path) -> None:
    """Oversize, unparsable and unsupported files are named instead of silently dropped."""
    project = _project(
        tmp_path / "project",
        {
            "core.py": _HELPER,
            "big.py": "x = 1\n" * 30_000,
            "broken.py": "def (:\n",
            "main.go": "package main\n",
        },
    )

    impact = _analyze(tmp_path, project, ["main.go"])

    assert {(s["file"], s["reason"]) for s in impact["skipped_files"]} == {
        ("big.py", "over_100kb"),
        ("broken.py", "parse_error"),
        ("main.go", "unsupported_language"),
    }
    assert impact["skipped_files_count"] == 3
    assert "3 source file(s) not analyzed" in impact["summary"]


def test_totals_count_every_skipped_file(tmp_path: Path) -> None:
    """The total is not the length of the list after it was cut."""
    project = _project(tmp_path / "project", {"f%02d.go" % i: "package main\n" for i in range(60)})

    impact = _analyze(tmp_path, project, ["f00.go"])

    assert len(impact["skipped_files"]) == 30
    assert impact["skipped_files_count"] == impact["totals"]["skipped_files"] == 60


def test_a_missing_root_is_unavailable_and_not_reported_as_safe(tmp_path: Path) -> None:
    """Every analysis entry point reports a root that does not exist as unavailable."""
    from sdlc_engine.analysis import call_graph_analyzer as analyzer

    missing = str(tmp_path / "nowhere")

    for result in (
        analyzer.analyze_impact_before_change(missing),
        analyzer.get_implementation_context(missing, ["a.py"]),
        analyzer.review_change_impact(missing, ["a.py"]),
        analyzer.snapshot_call_graph(missing),
        analyzer.get_orchestration_context("task", missing),
    ):
        assert result["call_graph_available"] is False
    assert analyzer.snapshot_call_graph(str(tmp_path))["call_graph_available"] is True
