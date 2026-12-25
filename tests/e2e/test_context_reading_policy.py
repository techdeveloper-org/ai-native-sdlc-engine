"""E2E tests for policy #6: which project files Level 1 reads, and what it keeps of them.

Each test runs the real compiled graph up to sdlc_init in its own process with a
throwaway home, offline, and writes the flow trace from the resulting state.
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
_NOTICE = "NOTICE: no context files loaded"
_GRAPH_SCRIPT = """
import json, sys
from pathlib import Path
from sdlc_engine.context.flow_trace_converter import write_flow_trace_json
from sdlc_engine.pipeline.orchestrator import create_flow_graph, create_initial_state

state = create_initial_state(project_root=sys.argv[1], user_message="x")
config = {"configurable": {"thread_id": "context-reading-policy"}}
report, final, done = {}, {}, False
stream = create_flow_graph(hook_mode=True).stream(state, config, stream_mode=["updates", "values"])
for mode, chunk in stream:
    if mode == "values":
        final = chunk
        if done:
            break
        continue
    update = chunk.get("level1_context")
    if update:
        report["data"] = update["context_data"]
        report["cache_hit"] = update["context_cache_hit"]
    done = "sdlc_init" in chunk
trace = json.loads(write_flow_trace_json(final, Path(sys.argv[2])).read_text(encoding="utf-8"))
entry = [e for e in trace["pipeline"] if e["step"] == "LEVEL_1_CONTEXT"][0]
report["traced"] = entry["policy_output"].get("files_loaded")
report["context_after_cleanup"] = final.get("context_data")
print("REPORT " + json.dumps(report))
"""


def _graph(tmp_path: Path, project: Path) -> dict:
    """Run the compiled graph up to sdlc_init on a project.

    Args:
        tmp_path: Temporary directory holding the home folder, which stays
            between calls so the context cache does too.
        project: Project folder.

    Returns:
        dict: The loader's context data and cache flag, the file labels in the
        flow trace, the context left after cleanup, and the process stderr.
    """
    home = tmp_path / "home"
    traces = tmp_path / "traces"
    traces.mkdir(exist_ok=True)
    if not (project / ".git").exists():
        subprocess.run(["git", "init", "-q"], cwd=project, check=True)
    env = {name: os.environ[name] for name in _PASSED_ON if name in os.environ}
    env.update(
        PATH=os.path.dirname(shutil.which("git")),
        HOME=str(home),
        USERPROFILE=str(home),
        SDLC_HOME=str(home),
        PYTHONPATH=os.pathsep.join([str(_ROOT), *filter(None, sys.path)]),
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
    )
    done = subprocess.run(
        [sys.executable, "-c", _GRAPH_SCRIPT, str(project), str(traces)],
        cwd=_ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=150,
        stdin=subprocess.DEVNULL,
    )
    marked = [line for line in done.stdout.splitlines() if line.startswith("REPORT ")]
    assert marked, done.stderr[-4000:]
    report = json.loads(marked[0].split(" ", 1)[1])
    report["stderr"] = done.stderr
    return report


def _project(tmp_path: Path, files: dict) -> Path:
    """Create a project folder holding the given files.

    Args:
        tmp_path: Temporary directory.
        files: File name to text or bytes.

    Returns:
        Path: The project folder.
    """
    project = tmp_path / "project"
    project.mkdir()
    for name, content in files.items():
        (project / name).write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
    return project


def test_md_file_wins_over_other_matches_and_drives_the_cache(tmp_path: Path) -> None:
    """README.md and SRS.md are read, and only their changes drop the cache."""
    project = _project(
        tmp_path,
        {
            "README.de.md": "GERMAN",
            "README.md": "ENGLISH",
            "SRS.docx": b"PK\x03\x04BINARY",
            "SRS.md": "REQUIREMENTS",
        },
    )

    first = _graph(tmp_path, project)
    (project / "README.de.md").write_text("GERMAN, longer now", encoding="utf-8")
    unrelated = _graph(tmp_path, project)
    (project / "README.md").write_text("ENGLISH, longer now", encoding="utf-8")
    changed = _graph(tmp_path, project)

    assert (first["data"]["readme"], first["data"]["srs"]) == ("ENGLISH", "REQUIREMENTS")
    assert unrelated["cache_hit"] is True
    assert unrelated["traced"] == ["SRS", "README"]
    assert changed["cache_hit"] is False
    assert changed["data"]["readme"] == "ENGLISH, longer now"


def test_other_extension_is_read_when_there_is_no_md(tmp_path: Path) -> None:
    """Without README.md the pattern still finds README.rst."""
    report = _graph(tmp_path, _project(tmp_path, {"README.rst": "RST ONLY"}))

    assert report["data"]["readme"] == "RST ONLY"
    assert report["traced"] == ["README"]


def test_cp1252_is_decoded_and_utf8_stays_utf8(tmp_path: Path) -> None:
    """A cp1252 file keeps its accents and dash; a UTF-8 file is not read as cp1252."""
    text = "caf\u00e9 \u2013 r\u00e9sum\u00e9"
    project = _project(tmp_path, {"README.md": text.encode("cp1252"), "CLAUDE.md": text + " \u65e5"})

    report = _graph(tmp_path, project)

    assert report["data"]["readme"] == text
    assert report["data"]["claude_md"] == text + " \u65e5"


def test_deduplication_removes_repeated_prose_but_no_code_or_structure(tmp_path: Path) -> None:
    """A sentence repeated from SRS.md goes; code blocks, headings, rows and short lines stay."""
    prose = "".join("The service keeps every order for seven full years, rule %d.\n" % n for n in range(12))
    kept = (
        "## Commands used by everybody here\n"
        "| command column | what the command does |\n"
        "- yes\n"
        "```bash\n"
        "pytest tests/unit -q --maxfail=1\n"
        "```\n"
        "````text\n"
        "```\n"
        "a fence inside a longer fence stays\n"
        "````\n"
        "    indented code line stays as well\n"
    )
    project = _project(tmp_path, {"SRS.md": prose + kept, "CLAUDE.md": prose + kept})

    report = _graph(tmp_path, project)

    assert report["data"]["_dedup_applied"] is True
    assert report["data"]["srs"] == prose + kept
    assert report["data"]["claude_md"] == kept


def test_fences_opened_on_list_items_survive_deduplication(tmp_path: Path) -> None:
    """A repeated code block stays when its fence follows a list marker."""
    prose = "".join("The service keeps every order for seven full years, rule %d.\n" % n for n in range(12))
    code = (
        "1. ```bash\n"
        "   pytest tests/unit -q --maxfail=1\n"
        "\n"
        "   python scripts/run_everything.py\n"
        "   ```\n"
        "- ```bash\n"
        "  ls\n"
        "  ```\n"
        "```\n"
        "kubectl apply -f k8s/deployment.yaml\n"
        "      ```\n"
        "kubectl rollout status deployment/engine\n"
        "```\n"
    )
    project = _project(tmp_path, {"SRS.md": prose + code, "CLAUDE.md": prose + code})

    report = _graph(tmp_path, project)

    assert report["data"]["_dedup_applied"] is True
    assert report["data"]["srs"] == prose + code
    assert report["data"]["claude_md"] == code


def test_inline_code_after_a_list_marker_is_not_taken_for_a_fence(tmp_path: Path) -> None:
    """Prose following inline triple backticks is still deduplicated, and code is not."""
    inline = "- ```ls```\n1. ```cd```\n"
    prose = "".join("The service keeps every order for seven full years, rule %d.\n" % n for n in range(12))
    block = "```\nkubectl apply -f k8s/deployment.yaml\n```\n"
    text = inline + prose + block
    project = _project(tmp_path, {"SRS.md": text, "CLAUDE.md": text})

    report = _graph(tmp_path, project)

    assert report["data"]["_dedup_applied"] is True
    assert report["data"]["claude_md"] == inline + block


def test_byte_order_mark_hides_neither_a_heading_nor_a_fence(tmp_path: Path) -> None:
    """A first-line heading stays with a BOM, and a BOM before a first fence keeps the pairing."""
    bom = b"\xef\xbb\xbf"
    heading = "# Ordering service of the warehouse\n"
    block = "```\nkubectl apply -f k8s/deployment.yaml\n```\n"
    prose = "".join("The service keeps every order for seven full years, rule %d.\n" % n for n in range(12))
    project = _project(
        tmp_path,
        {
            "SRS.md": bom + (heading + prose + block).encode("utf-8"),
            "README.md": bom + (block + prose).encode("utf-8"),
            "CLAUDE.md": bom + (heading + prose + block).encode("utf-8"),
        },
    )

    report = _graph(tmp_path, project)

    assert report["data"]["srs"] == heading + prose + block
    assert report["data"]["readme"] == block
    assert report["data"]["claude_md"] == heading + block


def test_byte_order_mark_does_not_protect_repeated_prose_or_force_cp1252(tmp_path: Path) -> None:
    """A repeated first sentence goes despite a BOM; a marked file with a bad byte stays UTF-8."""
    bom = b"\xef\xbb\xbf"
    prose = "".join("The service keeps every order for seven full years, rule %d.\n" % n for n in range(12))
    project = _project(
        tmp_path,
        {
            "SRS.md": prose,
            "CLAUDE.md": bom + prose.encode("utf-8"),
            "README.md": bom + "caf\u00e9 \u65e5 ".encode("utf-8") + b"\xff",
        },
    )

    report = _graph(tmp_path, project)

    assert report["data"]["claude_md"] == ""
    assert report["data"]["readme"] == "caf\u00e9 \u65e5 \ufffd"


def test_underlined_headings_survive_deduplication(tmp_path: Path) -> None:
    """Setext and RST headings stay; a sentence set off from a rule by a blank line goes."""
    prose = "".join("The service keeps every order for seven full years, rule %d.\n" % n for n in range(12))
    headings = (
        "Installation and configuration guide\n------------------------------------\n\n"
        "Operating the service in production\n===\n\n"
        "A heading long enough to wrap onto\na second line of the same title\n---\n\n"
        "************************************\nRunning the workers in the cluster\n"
        "************************************\n\n"
        "Restoring a backup after an outage\n~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~\n"
    )
    plain = "This closing sentence is ordinary repeated prose.\n\n----\n\n"
    text = prose + "\n" + plain + headings
    project = _project(tmp_path, {"SRS.md": text, "CLAUDE.md": text})

    report = _graph(tmp_path, project)

    assert report["data"]["_dedup_applied"] is True
    assert report["data"]["srs"] == text
    assert report["data"]["claude_md"] == "\n\n----\n\n" + headings


def test_stderr_names_loaded_files_on_a_fresh_read_and_on_a_cache_hit(tmp_path: Path) -> None:
    """Both runs list the files that were loaded and no file that is absent."""
    project = _project(tmp_path, {"README.md": "r", "SRS.md": "s"})

    first = _graph(tmp_path, project)
    second = _graph(tmp_path, project)

    assert (first["cache_hit"], second["cache_hit"]) == (False, True)
    for run in (first, second):
        assert "[CONTEXT LOADER] Loaded SRS" in run["stderr"]
        assert "[CONTEXT LOADER] Loaded README" in run["stderr"]
        assert "Loaded CLAUDE.md" not in run["stderr"]


def test_project_without_context_files_is_reported_on_both_runs(tmp_path: Path) -> None:
    """No files gives a notice and an empty trace list, on a cache hit too; nothing blocks."""
    project = _project(tmp_path, {"main.py": "x = 1\n"})

    first = _graph(tmp_path, project)
    second = _graph(tmp_path, project)

    assert (first["traced"], second["traced"]) == ([], [])
    assert second["cache_hit"] is True
    assert _NOTICE in first["stderr"] and _NOTICE in second["stderr"]


def test_loaded_files_are_traced_then_dropped_and_not_saved_raw(tmp_path: Path) -> None:
    """The trace names the files after cleanup drops the text, and context-raw.json is not written."""
    project = _project(tmp_path, {"README.md": "r", "SRS.md": "s", "CLAUDE.md": "c"})

    report = _graph(tmp_path, project)

    assert report["traced"] == ["SRS", "README", "CLAUDE.md"]
    assert _NOTICE not in report["stderr"]
    assert report["context_after_cleanup"] is None
    assert not list((tmp_path / "home").rglob("context-raw.json"))
