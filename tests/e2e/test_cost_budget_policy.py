"""What policies/cost-and-token-budget-policy.md says happens, on the real full-mode graph.

Each test runs the compiled graph in a child process with ``LLM_PROVIDER=claude_cli``
(one uses ``auto``) and a stand-in ``claude`` executable on PATH, so the real provider,
step 4 and the auto-fixer do the work. Nothing leaves the machine or calls a model, and
no real key is passed on.
"""

import json
import os
import shutil
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

pytestmark = pytest.mark.e2e

_ROOT = Path(__file__).resolve().parents[2]
_PASSED_ON = ("SYSTEMROOT", "COMSPEC", "PATHEXT", "TEMP", "TMP")
_END = "END-OF-TEMPLATE"

_FAKE_CLAUDE = """
import json, os, sys

prompt = sys.stdin.buffer.read().decode("utf-8")
with open(os.environ["FAKE_CALLS"], "a", encoding="utf-8") as handle:
    handle.write(json.dumps({"argv": sys.argv[1:], "stdin": prompt, "api_key": "ANTHROPIC_API_KEY" in os.environ}) + chr(10))
for name in filter(None, os.environ.get("FAKE_BOM", "").split(os.pathsep)):
    if "opus" in sys.argv:
        with open(name, "rb+") as handle:
            body = handle.read()
            if not body.startswith(b"\\xef\\xbb\\xbf"):
                handle.seek(0)
                handle.write(b"\\xef\\xbb\\xbf" + body)
for name in os.environ["FAKE_FILES"].split(","):
    print("File: " + name)
print("done")
"""

_LAUNCHER = """
import json, logging, os, sys
from pathlib import Path

from sdlc_engine.shared.config.config_loader import load_workflow_config

load_workflow_config()

from sdlc_engine.pipeline import orchestrator

project, out, review = sys.argv[1], sys.argv[2], sys.argv[3]
warnings = []


class Collect(logging.Handler):
    def emit(self, record):
        warnings.append(record.getMessage())


logging.getLogger("sdlc_engine.sonarqube.sonar_auto_fixer").addHandler(Collect(logging.WARNING))
if review == "fail":
    orchestrator.step5_pull_request_node = lambda state: {
        "step5_review_passed": False,
        "step5_status": "OK",
        "step5_review_issues": ["still broken"],
    }

graph = orchestrator.create_flow_graph(hook_mode=False)
state = {
    "session_id": "cost-e2e",
    "project_root": project,
    "task_description": "fix app.py",
    "user_message": "fix app.py",
}
config = {"configurable": {"thread_id": "cost-e2e"}, "recursion_limit": 200}
nodes, fixes = [], []
for event in graph.stream(state, config=config):
    nodes += list(event)
    update = event.get("sdlc_step4_implementation")
    if update:
        fixes.append(update.get("step4_auto_fix_result"))
kept = graph.get_state(config).values.get("step4_auto_fix_result")
Path(out).write_text(json.dumps({"nodes": nodes, "fixes": fixes, "kept": kept, "warnings": warnings}, default=str), encoding="utf-8")
"""


def _bare_excepts(count: int, prefix: str = "f") -> str:
    """Return Python source with ``count`` bare except clauses.

    Args:
        count: Number of functions.
        prefix: Function name prefix.

    Returns:
        str: Source text.
    """
    block = "def %s%d():\n    try:\n        pass\n    except:\n        pass\n"
    return "".join(block % (prefix, index) for index in range(count))


def _left(path: Path) -> int:
    """Count the bare except clauses still in a file.

    Args:
        path: Python file.

    Returns:
        int: Number of clauses.
    """
    return path.read_text(encoding="utf-8").count("except:\n")


def _run(
    tmp_path: Path, files: dict, review: str = "real", template: str = "Plan the task.\n", reported: tuple = ("app.py",), extra: dict = None,
    config: dict = None
) -> tuple:
    """Run the full-mode graph on a fresh project, from a folder outside it.

    Args:
        tmp_path: Temporary directory.
        files: Source text or bytes by file name.
        review: ``fail`` to make every step 5 review fail.
        template: Body of the orchestration template.
        reported: Files the fake claude says it modified.
        extra: Environment variables added to the run.
        config: Engine JSON config written under the run's home folder.

    Returns:
        tuple: Project folder, graph report and fake claude calls.
    """
    project, home, library, tools = (tmp_path / name for name in ("project", "home", "library", "tools"))
    for folder in (project, home, library, tools):
        folder.mkdir()
    for name, text in files.items():
        if isinstance(text, bytes):
            (project / name).write_bytes(text)
        else:
            (project / name).write_text(text, encoding="utf-8")
    if config:
        (home / ".sdlc").mkdir()
        (home / ".sdlc" / "config.json").write_text(json.dumps(config), encoding="utf-8")
    (library / "ORCHESTRATION_TEMPLATE.md").write_text("# Template\n\n" + template + _END + "\n", encoding="utf-8")
    (library / "VERSION").write_text("1.0.0\n", encoding="utf-8")
    fake = tools / "fake_claude.py"
    fake.write_text(_FAKE_CLAUDE, encoding="utf-8")
    if os.name == "nt":
        (tools / "claude.cmd").write_text('@"%s" "%s" %%*\n' % (sys.executable, fake), encoding="utf-8")
    else:
        launcher = tools / "claude"
        launcher.write_text('#!/bin/sh\nexec "%s" "%s" "$@"\n' % (sys.executable, fake), encoding="utf-8")
        launcher.chmod(0o755)

    env = {name: os.environ[name] for name in _PASSED_ON if name in os.environ}
    env.update(
        PATH=os.pathsep.join([str(tools), os.path.dirname(shutil.which("git"))]),
        HOME=str(home),
        USERPROFILE=str(home),
        SDLC_HOME=str(home),
        PYTHONPATH=os.pathsep.join([str(_ROOT), *filter(None, sys.path)]),
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
        CLAUDE_GLOBAL_LIB_PATH=str(library),
        CLAUDE_HOOK_MODE="0",
        LLM_PROVIDER="claude_cli",
        FAKE_CALLS=str(tmp_path / "calls.jsonl"),
        FAKE_FILES=",".join(reported),
    )
    env.update(extra or {})
    subprocess.run(["git", "init", "-q"], cwd=project, env=env, check=True)
    out = tmp_path / "report.json"
    done = subprocess.run(
        [sys.executable, "-c", _LAUNCHER, str(project), str(out), review],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=170,
    )
    assert done.returncode == 0, done.stderr[-3000:]
    calls_file = tmp_path / "calls.jsonl"
    lines = calls_file.read_text(encoding="utf-8").splitlines() if calls_file.exists() else []
    calls = [json.loads(line) for line in lines]
    return project, json.loads(out.read_text(encoding="utf-8")), calls


def _implementation_calls(calls: list) -> list:
    """Return the calls made with the deep tier, which is step 4.

    Args:
        calls: Calls recorded by the fake claude.

    Returns:
        list: Matching calls.
    """
    return [call for call in calls if "opus" in call["argv"]]


def _warning(report: dict, start: str) -> str:
    """Return the auto-fixer warnings that start with a phrase.

    Args:
        report: Graph report of the run.
        start: Phrase the warning starts with.

    Returns:
        str: Matching messages joined.
    """
    return " ".join(line for line in report["warnings"] if line.startswith("SonarQube auto-fix " + start))


def test_long_prompt_reaches_claude_once_and_whole_on_stdin(tmp_path: Path) -> None:
    """A 30k prompt goes to the CLI on stdin, not cut and not doubled."""
    body = "Plan the task.\n" + "detail line\n" * 2500
    _, _, calls = _run(tmp_path, {"app.py": "x = 1\n"}, template=body)

    (call,) = _implementation_calls(calls)
    assert call["argv"] == ["-p", "--model", "opus"]
    assert len(call["stdin"]) > 30000
    assert "[truncated]" not in call["stdin"]
    assert call["stdin"].count(_END) == 1
    assert not call["stdin"].startswith("SYSTEM:")


def test_auto_fix_changes_only_scanned_files_and_says_so(tmp_path: Path) -> None:
    """From another folder, the reported file is fixed, others are left, and the change is warned about."""
    files = {"app.py": _bare_excepts(1), "untouched.py": _bare_excepts(2, "g")}
    project, report, _ = _run(tmp_path, files)

    assert _left(project / "app.py") == 0
    assert (project / "app.py.bak").is_file()
    assert _left(project / "untouched.py") == 2
    assert not (project / "untouched.py.bak").exists()
    assert report["kept"]["files_changed"] == ["app.py"]
    assert report["kept"]["findings_remaining"] == 0
    assert "app.py" in _warning(report, "rewrote")
    assert "untouched.py" not in _warning(report, "rewrote")
    assert not _warning(report, "left")


def test_clean_file_is_not_rewritten_and_no_warning_is_logged(tmp_path: Path) -> None:
    """With nothing to fix there is no edit, no backup, no result and no warning."""
    project, report, _ = _run(tmp_path, {"app.py": "x = 1\n"})

    assert (project / "app.py").read_text(encoding="utf-8") == "x = 1\n"
    assert not (project / "app.py.bak").exists()
    assert report["fixes"] == [None]
    assert report["kept"] is None
    assert report["warnings"] == []


def test_eval_is_reported_not_edited(tmp_path: Path) -> None:
    """An eval call keeps its line, gets no comment and is listed as left."""
    source = "def run(text):\n    return eval(text)\n"
    project, report, _ = _run(tmp_path, {"app.py": source})

    assert (project / "app.py").read_text(encoding="utf-8") == source
    assert not (project / "app.py.bak").exists()
    assert report["kept"]["files_changed"] == []
    assert report["kept"]["files_with_findings_left"] == ["app.py"]
    assert "app.py" in _warning(report, "left")
    assert not _warning(report, "rewrote")


def test_failing_review_gives_two_iterations_in_each_of_four_passes(tmp_path: Path) -> None:
    """The limit is per pass, so four passes fix up to eight batches of one file."""
    project, report, _ = _run(tmp_path, {"app.py": _bare_excepts(90)}, review="fail")

    assert report["nodes"].count("sdlc_step4_implementation") == 4
    assert [fix["iterations"] for fix in report["fixes"]] == [2, 2, 2, 2]
    assert _left(project / "app.py") == 10
    assert "app.py" in _warning(report, "left")


def _runs(path: Path) -> str:
    """Execute a module and return what it wrote to stderr.

    Args:
        path: Python file.

    Returns:
        str: Empty when the module ran cleanly.
    """
    done = subprocess.run([sys.executable, "-I", str(path)], capture_output=True, text=True, timeout=60)
    return done.stderr if done.returncode else ""


_REPORT_ONLY = {
    "cred.py": 'password = "hunter22"\nprint(password)\n',
    "late.py": 'password = "hunter22"\nimport os\nprint(os.sep, password)\n',
    "names.py": "from os import path, sep\nprint(sep)\n",
    "todo.py": "x = 1  # TODO: later\nprint(x)\n",
}


def test_edits_that_could_break_a_module_are_reported_only(tmp_path: Path) -> None:
    """A credential with no earlier ``import os``, a multi-name import and a TODO are left alone."""
    project, report, _ = _run(tmp_path, _REPORT_ONLY, reported=tuple(_REPORT_ONLY))

    for name, source in _REPORT_ONLY.items():
        assert (project / name).read_text(encoding="utf-8") == source, name
        assert not (project / (name + ".bak")).exists(), name
        assert _runs(project / name) == "", name
    assert report["kept"]["files_changed"] == []
    assert report["kept"]["files_with_findings_left"] == sorted(_REPORT_ONLY)


_NOT_A_LONE_CREDENTIAL = {
    "call.py": 'import os\nclient = dict(token="abcd1234", host="db", port=5432)\nprint(os.sep, client["host"])\n',
    "url.py": 'import os\nurl = "host=db user=app password=\'hunter22\'"\nprint(os.sep, url.split("password=")[1])\n',
    "rebound.py": 'import os\npassword = "hunter22"\nos = "linux"\nprint(os.upper(), password)\n',
    "param.py": 'import os\ndef f(os):\n    token = "abcd1234"\n    return os, token\nprint(f(1), os.sep)\n',
    "comment.py": 'import os\npassword = "hunter22"  # rotate monthly\nprint(os.sep, password)\n',
    "second.py": 'import os\npassword = "hunter22"; user = "app"\nprint(os.sep, user)\n',
    "keyword.py": 'import os\nclient = dict(\n    token="abcd1234"\n)\nprint(os.sep, client["token"])\n',
    "text.py": 'import os\nhelp_text = """\npassword = "hunter22"\n"""\nprint(os.sep, help_text)\n',
}


def test_lines_that_are_not_a_lone_credential_assignment_are_reported_only(tmp_path: Path) -> None:
    """With ``import os`` present, nothing but a lone credential assignment may be replaced."""
    project, report, _ = _run(tmp_path, _NOT_A_LONE_CREDENTIAL, reported=tuple(_NOT_A_LONE_CREDENTIAL))

    for name, source in _NOT_A_LONE_CREDENTIAL.items():
        assert (project / name).read_text(encoding="utf-8") == source, name
        assert not (project / (name + ".bak")).exists(), name
        assert _runs(project / name) == "", name
    assert report["kept"]["files_changed"] == []
    assert report["kept"]["files_with_findings_left"] == sorted(_NOT_A_LONE_CREDENTIAL)


def test_credential_and_lone_imports_are_fixed_and_the_modules_still_run(tmp_path: Path) -> None:
    """With ``import os`` the credential is rewritten, and only unused imports are deleted."""
    files = {
        "cred.py": 'import os\npassword = "hunter22"\nprint(password)\n',
        "imports.py": "import json\nimport shutil\nimport sys\nprint(sys.argv[0])\n",
    }
    project, report, _ = _run(tmp_path, files, reported=tuple(files))

    assert (project / "cred.py").read_text(encoding="utf-8") == (
        'import os\npassword = os.environ.get("PASSWORD", "")\nprint(password)\n'
    )
    assert (project / "imports.py").read_text(encoding="utf-8") == "import sys\nprint(sys.argv[0])\n"
    for name in files:
        assert _runs(project / name) == "", name
    assert report["kept"]["files_changed"] == sorted(files)
    assert report["kept"]["findings_remaining"] == 0


_STAND_IN = "placeholder-not-a-key"


@pytest.mark.parametrize(
    "given,billed",
    [
        ({}, False),
        ({"extra": {"ANTHROPIC_API_KEY": _STAND_IN}}, True),
        ({"config": {"anthropic": {"api_key": _STAND_IN}}}, True),
    ],
    ids=["no-key", "key-in-environment", "key-in-config-file"],
)
def test_claude_cli_only_still_hands_an_api_key_to_claude(tmp_path: Path, given: dict, billed: bool) -> None:
    """``LLM_PROVIDER=claude_cli`` passes a configured key to the CLI, and the policy says to unset it."""
    _, _, calls = _run(tmp_path, {"app.py": "x = 1\n"}, **given)

    assert calls
    assert {call["api_key"] for call in calls} == {billed}
    policy = (_ROOT / "policies" / "cost-and-token-budget-policy.md").read_text(encoding="utf-8")
    spend = " ".join(policy.split("## 3.")[1].split("## 4.")[0].split())
    if billed:
        assert "`ANTHROPIC_API_KEY` must also be unset" in spend
        assert "`anthropic.api_key`" in spend
    example = (_ROOT / ".env.example").read_text(encoding="utf-8")
    section = example.split("# --- Claude CLI")[1].split("# --- Anthropic API")[0]
    assert "bills ANTHROPIC_API_KEY when it is set" in section
    assert "subscription via" not in example
    help_text = (_ROOT / "sdlc_engine" / "shared" / "errors" / "error_messages.py").read_text(encoding="utf-8")
    assert "uses your Anthropic subscription" not in help_text


_HEADER = b"# -*- coding: cp1252 -*-\r\n"


def test_auto_fix_keeps_cp1252_bytes_and_line_endings(tmp_path: Path) -> None:
    """Only the fixed text changes in a CRLF cp1252 module and in an LF module."""
    legacy = _HEADER + b'name = "caf\xe9"\r\ntry:\r\n    pass\r\nexcept:  # \xe9\r\n    pass\r\n'
    unix = b"try:\n    pass\nexcept:\n    pass\n"
    files = {"legacy.py": legacy, "unix.py": unix}
    project, report, _ = _run(tmp_path, files, reported=tuple(files))

    for name, source in files.items():
        assert (project / name).read_bytes() == source.replace(b"except:", b"except Exception:"), name
        assert (project / (name + ".bak")).read_bytes() == source, name
        assert _runs(project / name) == "", name
    assert report["kept"]["findings_remaining"] == 0


def test_cp1252_module_with_nothing_to_fix_is_left_byte_for_byte(tmp_path: Path) -> None:
    """A clean cp1252 module is not rewritten and gets no backup."""
    source = _HEADER + b'name = "caf\xe9"\r\n'
    project, _, _ = _run(tmp_path, {"app.py": source})

    assert (project / "app.py").read_bytes() == source
    assert not (project / "app.py.bak").exists()


class _StandInApi(BaseHTTPRequestHandler):
    """A loopback stand-in for the OpenAI chat completions API that records each path."""

    paths: list = []

    def do_POST(self) -> None:
        """Answer any request with a reply that names app.py as modified."""
        self.rfile.read(int(self.headers["Content-Length"]))
        self.paths.append(self.path)
        message = {"role": "assistant", "content": "File: app.py\ndone"}
        reply = {
            "id": "chatcmpl-1",
            "object": "chat.completion",
            "created": 0,
            "model": "stand-in",
            "choices": [{"index": 0, "message": message, "finish_reason": "stop"}],
        }
        body = json.dumps(reply).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: object) -> None:
        """Keep the server quiet."""


@pytest.mark.parametrize("with_key", [True, False], ids=["paid-api-configured", "no-key"])
def test_auto_uses_a_configured_paid_api_before_the_cli_as_documented(tmp_path: Path, with_key: bool) -> None:
    """``auto`` sends step 4 to a configured API, else to the CLI, in the order .env.example gives."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), _StandInApi)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    _StandInApi.paths = []
    extra = {"LLM_PROVIDER": "auto", "OPENAI_BASE_URL": "http://127.0.0.1:%d/v1" % server.server_port}
    if with_key:
        extra["OPENAI_API_KEY"] = _STAND_IN
    try:
        _, _, calls = _run(tmp_path, {"app.py": "x = 1\n"}, extra=extra)
    finally:
        server.shutdown()
        server.server_close()

    assert bool(_StandInApi.paths) == with_key
    assert bool(_implementation_calls(calls)) != with_key
    example = (_ROOT / ".env.example").read_text(encoding="utf-8")
    assert "gemini -> anthropic -> openai -> claude_cli -> ollama" in example


_BOM = b"\xef\xbb\xbf"


def _run_adding_marks(tmp_path: Path, files: dict) -> tuple:
    """Run the graph with the stand-in claude putting a BOM on every file during step 4.

    Pre-flight strips a mark that is there before the run, so it has to arrive later.

    Args:
        tmp_path: Temporary directory.
        files: Source bytes by file name, without a mark.

    Returns:
        tuple: Project folder and graph report.
    """
    marked = os.pathsep.join(str(tmp_path / "project" / name) for name in files)
    project, report, _ = _run(tmp_path, files, reported=tuple(files), extra={"FAKE_BOM": marked})
    return project, report


def test_auto_fix_treats_a_bom_file_like_any_other_and_keeps_the_mark(tmp_path: Path) -> None:
    """A BOM does not stop the three fixes, including a deletion of the first line."""
    files = {
        "bare.py": b"try:\r\n    pass\r\nexcept:\r\n    pass\r\n",
        "cred.py": b'import os\npassword = "hunter22"\nprint(password)\n',
        "imports.py": b"import json\nimport sys\nprint(sys.argv[0])\n",
    }
    project, report = _run_adding_marks(tmp_path, files)

    fixed = {
        "bare.py": files["bare.py"].replace(b"except:", b"except Exception:"),
        "cred.py": files["cred.py"].replace(b'"hunter22"', b'os.environ.get("PASSWORD", "")'),
        "imports.py": b"import sys\nprint(sys.argv[0])\n",
    }
    for name, source in fixed.items():
        assert (project / name).read_bytes() == _BOM + source, name
        assert _runs(project / name) == "", name
    assert report["kept"]["files_changed"] == sorted(files)
    assert report["kept"]["findings_remaining"] == 0


def test_bom_file_with_nothing_safe_to_fix_is_left_byte_for_byte(tmp_path: Path) -> None:
    """A used import stays and a credential with no ``import os`` is only reported."""
    files = {
        "clean.py": b"import sys\r\nprint(sys.argv[0])\r\n",
        "cred.py": b'password = "hunter22"\nprint(password)\n',
    }
    project, report = _run_adding_marks(tmp_path, files)

    for name, source in files.items():
        assert (project / name).read_bytes() == _BOM + source, name
        assert not (project / (name + ".bak")).exists(), name
    assert report["kept"]["files_changed"] == []
    assert report["kept"]["files_with_findings_left"] == ["cred.py"]
