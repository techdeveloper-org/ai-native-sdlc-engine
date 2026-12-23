"""Unresolved pre-flight failures reach a person before Level 1 (#368)."""

import uuid
from pathlib import Path

import pytest

from sdlc_engine.pipeline.orchestrator import create_flow_graph
from sdlc_engine.security import preflight_merge
from sdlc_engine.security.path_scan import rewrite_source

BS = chr(92)
BAD = "x = \u201ca\u201d\n".encode("utf-8")


class _Terminal:
    """Stand-in stream that reports a terminal."""

    def __init__(self, stream) -> None:
        """Wrap a stream.

        Args:
            stream: Real stream to write through to.
        """
        self._stream = stream

    def isatty(self) -> bool:
        """Report a terminal.

        Returns:
            bool: Always True.
        """
        return True

    def __getattr__(self, name: str):
        """Delegate everything else.

        Args:
            name: Attribute name.

        Returns:
            Any: The wrapped attribute.
        """
        return getattr(self._stream, name)


def _run(root: Path) -> tuple:
    """Stream the real graph until Level 1 or the output node.

    Args:
        root: Project directory.

    Returns:
        tuple: Visited node names and merged updates.
    """
    (root / "m.py").write_bytes(BAD)
    visited, merged = [], {}
    config = {"configurable": {"thread_id": uuid.uuid4().hex}, "recursion_limit": 60}
    for event in create_flow_graph().stream({"project_root": str(root)}, config, stream_mode="updates"):
        ((node, update),) = event.items()
        visited.append(node)
        merged.update(update or {})
        if node.startswith("level1") or node == "sdlc_output":
            break
    return visited, merged


def test_headless_run_continues_and_names_the_file(tmp_path: Path, monkeypatch, capsys) -> None:
    """The default headless run goes on and says what needs fixing.

    Args:
        tmp_path: Temporary project directory.
        monkeypatch: Pytest patcher.
        capsys: Captured output.
    """
    monkeypatch.delenv("SDLC_STRICT_PREFLIGHT", raising=False)
    visited, _ = _run(tmp_path)
    assert visited[-2:] == ["preflight_guard_escalate", "level1_session"]
    assert "m.py" in capsys.readouterr().err


def test_strict_headless_run_stops(tmp_path: Path, monkeypatch, capsys) -> None:
    """Strict mode never reaches Level 1 and writes the CI summary.

    Args:
        tmp_path: Temporary project directory.
        monkeypatch: Pytest patcher.
        capsys: Captured output.
    """
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("SDLC_STRICT_PREFLIGHT", "1")
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    visited, merged = _run(tmp_path)
    assert visited[-2:] == ["preflight_guard_escalate", "sdlc_output"]
    assert merged["final_status"] == "BLOCKED"
    assert "m.py" in summary.read_text(encoding="utf-8")


@pytest.mark.parametrize("answer, status", [("abort", "BLOCKED"), ("continue", None), ("", None)])
def test_person_at_a_terminal_decides(monkeypatch, answer: str, status) -> None:
    """Abort only when the person says so.

    Args:
        monkeypatch: Pytest patcher.
        answer: Typed reply.
        status: Expected status update.
    """
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.setattr("sys.stdin", _Terminal(preflight_merge.sys.stdin))
    monkeypatch.setattr("sys.stdout", _Terminal(preflight_merge.sys.stdout))
    monkeypatch.setattr("builtins.input", lambda _prompt: answer)
    update = preflight_merge.preflight_guard_escalate_node({"preflight_status": "FAILED"})
    assert update.get("preflight_status") == status


@pytest.mark.parametrize(
    "comment, converted", [("C:" + BS + "tmp,or" + BS + "t", False), ("C:" + BS + "a,b" + BS + "x", True)]
)
def test_punctuated_tail_with_an_escape_is_reported(comment: str, converted: bool) -> None:
    """A one-letter escape after punctuation is prose; a normal name is not.

    Args:
        comment: Comment text.
        converted: Whether the auto-fix may convert it.
    """
    source = "# " + comment + "\n"
    assert (rewrite_source(source)[0] != source) is converted
