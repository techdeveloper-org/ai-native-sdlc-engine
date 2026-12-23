"""Level 0 behaviour inside the compiled graph and after a fix pass (#365)."""

import subprocess
import sys
import uuid
from pathlib import Path
from unittest import mock

import pytest
from langgraph.graph import END, START, StateGraph

from sdlc_engine.pipeline import checkpointer
from sdlc_engine.pipeline.orchestrator import create_flow_graph, create_initial_state
from sdlc_engine.routing.state_definition import FlowState
from sdlc_engine.security import preflight_recovery
from sdlc_engine.security.encoding_scan import UTF8_BOM
from sdlc_engine.security.path_scan import analyze_source, rewrite_source
from sdlc_engine.security.preflight_recovery import fix_preflight_guard_issues

FLOW = Path(__file__).resolve().parent.parent / "scripts" / "3-level-flow.py"
BS = chr(92)


def test_graph_delivers_the_input_values_to_nodes() -> None:
    """Session id and user message must survive the state reducers."""
    seen = {}

    def node(state: FlowState) -> dict:
        """Record what the node receives.

        Args:
            state: Graph state.

        Returns:
            dict: No updates.
        """
        seen.update(state)
        return {}

    graph = StateGraph(FlowState)
    graph.add_node("node", node)
    graph.add_edge(START, "node")
    graph.add_edge("node", END)
    graph.compile().invoke({"session_id": "S-1", "user_message": "hello", "is_java_project": True})
    assert (seen["session_id"], seen["user_message"], seen["is_java_project"]) == ("S-1", "hello", True)


def _state(root: Path, **extra) -> dict:
    """Build a fixer state for a failing encoding check.

    Args:
        root: Project directory.
        **extra: Additional state fields.

    Returns:
        dict: State.
    """
    base = {
        "project_root": str(root),
        "unicode_check": True,
        "windows_path_check": True,
        "encoding_check": False,
        "backup_base_dir": str(root.parent / (root.name + "-backups")),
    }
    base.update(extra)
    return base


def test_fix_without_session_id_still_takes_a_backup(tmp_path: Path) -> None:
    """Never rewrite without a backup.

    Args:
        tmp_path: Temporary project directory.
    """
    (tmp_path / "m.py").write_bytes(UTF8_BOM + b"x = 1\n")
    state = _state(tmp_path)
    fix_preflight_guard_issues(state)
    saved = [p for p in Path(state["backup_base_dir"]).rglob("*") if p.is_file()]
    assert any(p.read_bytes() == UTF8_BOM + b"x = 1\n" for p in saved)


def test_failure_before_backup_keeps_later_edits(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """An older backup must not overwrite a newer file.

    Args:
        tmp_path: Temporary project directory.
        monkeypatch: Pytest patcher.
    """
    target = tmp_path / "m.py"
    target.write_bytes(UTF8_BOM + b"x = 1\n")
    state = _state(tmp_path, session_id="S-2")
    fix_preflight_guard_issues(dict(state))
    target.write_bytes(UTF8_BOM + b"x = 2\n")

    def boom(_data: bytes) -> bytes:
        """Fail before any backup is taken.

        Args:
            _data: Ignored content.

        Raises:
            RuntimeError: Always.
        """
        raise RuntimeError("boom")

    monkeypatch.setattr(preflight_recovery, "safe_rewrite", boom)
    fix_preflight_guard_issues(dict(state, encoding_bom_files=["m.py"]))
    assert target.read_bytes() == UTF8_BOM + b"x = 2\n"


def test_unfixable_remainder_is_not_reported_as_success(tmp_path: Path) -> None:
    """A BOM that cannot be removed leaves the fix incomplete and named.

    Args:
        tmp_path: Temporary project directory.
    """
    (tmp_path / "m.py").write_bytes(UTF8_BOM + b"# coding: cp1252\nx = 1\n")
    result = fix_preflight_guard_issues(_state(tmp_path))
    assert result["auto_fix_complete"] is False
    assert result["encoding_manual_only"] is True
    assert any("m.py" in error for error in result["preflight_fix_errors"])


@pytest.mark.parametrize("tail", [" then type y" + BS + "n", "; split on a" + BS + "b"])
def test_comment_with_later_backslash_is_not_rewritten(tail: str) -> None:
    """Only report a comment whose other words contain backslashes.

    Args:
        tail: Text following the path.
    """
    source = "# C:" + BS + "tmp" + tail + "\n"
    assert rewrite_source(source)[0] == source
    assert analyze_source(source)


def test_path_ok_is_honoured_in_a_file_with_a_syntax_error() -> None:
    """The allow marker works even when the file does not parse."""
    source = 'x = r"C:' + BS + "Users" + BS + 'a"  # path-ok\n(\n'
    assert analyze_source(source) == []


@pytest.mark.parametrize("form", ["space", "missing"])
def test_entry_point_never_falls_back_to_the_current_directory(tmp_path: Path, form: str) -> None:
    """A project that does not exist stops the run.

    Args:
        tmp_path: Temporary directory.
        form: How the project argument is written.
    """
    missing = str(tmp_path / "nope")
    project = ["--project", missing] if form == "space" else [f"--project={missing}"]
    done = subprocess.run(
        [sys.executable, str(FLOW), "--invoked-by=plan", "--message=x"] + project,
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert done.returncode == 2
    assert "does not exist" in done.stderr


@pytest.mark.parametrize(
    "comment",
    [
        "C:" + BS + "tmp; then type y" + BS + "n",
        "C:" + BS + "Temp Then Press Y" + BS + "n Now",
    ],
)
def test_ambiguous_comment_tails_are_never_rewritten(comment: str) -> None:
    """Capitalised or punctuated words do not make prose a folder name.

    Args:
        comment: Comment text.
    """
    source = "# " + comment + "\n"
    assert rewrite_source(source)[0] == source


def test_path_ok_covers_a_bare_root_in_an_unparsed_file() -> None:
    """The allow marker covers drive roots too."""
    assert analyze_source('x = "C:' + BS + BS + '"  # path-ok\n(\n') == []


@pytest.mark.parametrize("bad", ["..", "../../x", "a/b", "a" + BS + "b", ""])
def test_unsafe_session_ids_never_enter_the_state(bad: str) -> None:
    """A session id is used as a directory name, so it must be one.

    Args:
        bad: Unsafe identifier.
    """
    assert not create_initial_state(bad, ".", "m").get("session_id")


def test_read_only_file_gets_one_fix_pass_in_the_graph(tmp_path: Path) -> None:
    """A pass that changes nothing is not repeated.

    Args:
        tmp_path: Temporary project directory.
    """
    target = tmp_path / "m.py"
    target.write_bytes(UTF8_BOM + b"x = 1\n")
    target.chmod(0o444)
    visited = []
    try:
        state = {"project_root": str(tmp_path), "session_id": "S-3"}
        config = {"configurable": {"thread_id": uuid.uuid4().hex}, "recursion_limit": 60}
        with mock.patch.object(preflight_recovery, "_atomic_write_bytes", side_effect=PermissionError("locked")):
            for event in create_flow_graph().stream(state, config, stream_mode="updates"):
                node = next(iter(event))
                visited.append(node)
                if node.startswith("level1"):
                    break
    finally:
        target.chmod(0o644)
    assert visited.count("fix_preflight_guard") == 1


def test_a_new_run_starts_with_clean_retry_state() -> None:
    """A saved state from an earlier run must not suppress the next fix pass."""
    state = create_initial_state("S-4", ".", "m")
    assert (state["preflight_no_progress"], state["preflight_retry_count"]) == (False, 0)


def test_sqlite_saver_is_an_instance_not_a_context_manager(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The saver is built from a connection, never from from_conn_string.

    Args:
        tmp_path: Temporary directory.
        monkeypatch: Pytest patcher.
    """

    class FakeSaver:
        """Stand-in with the same two constructors as SqliteSaver."""

        def __init__(self, conn) -> None:
            """Keep the connection.

            Args:
                conn: Database connection.
            """
            self.conn = conn

        @classmethod
        def from_conn_string(cls, _path: str) -> None:
            """Fail if used.

            Args:
                _path: Ignored.

            Raises:
                AssertionError: Always.
            """
            raise AssertionError("from_conn_string returns a context manager")

    monkeypatch.setattr(checkpointer, "_SqliteSaverClass", FakeSaver)
    monkeypatch.setattr(checkpointer, "_SQLITE_SAVER_AVAILABLE", True)
    saver = checkpointer._create_sqlite_saver(str(tmp_path / "db.sqlite"))
    assert saver.conn.execute("select 1").fetchone() == (1,)
    saver.conn.close()
