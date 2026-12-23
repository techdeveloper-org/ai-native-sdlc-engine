"""Internal imports resolve and step outcomes are reported truthfully (#369)."""

import ast
import importlib
import os
import subprocess
import sys
from pathlib import Path

import pytest

from sdlc_engine.pipeline import orchestrator, subgraph
from sdlc_engine.routing.sdlc_pipeline_routes import route_after_step5_review
from sdlc_engine.routing.state_definition import FlowState
from sdlc_engine.shared.utils import path_resolver

ROOT = Path(__file__).resolve().parents[1]
STALE_ROOTS = {"utils", "base", "session_hooks", "session_mcp_server"}


def _imports():
    """Yield every import of an engine module or of a removed top-level name.

    Yields:
        tuple: Source location, target module and imported names.
    """
    for path in sorted((ROOT / "sdlc_engine").rglob("*.py")):
        package = list(path.relative_to(ROOT).with_suffix("").parts)[:-1]
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8-sig"))):
            if not isinstance(node, ast.ImportFrom):
                continue
            target = node.module or ""
            if node.level:
                base = package[: len(package) - (node.level - 1)]
                target = ".".join(base + ([node.module] if node.module else []))
            if target.split(".")[0] not in STALE_ROOTS | {"sdlc_engine"}:
                continue
            yield f"{path.relative_to(ROOT)}:{node.lineno}", target, [a.name for a in node.names]


def _unresolved_imports() -> list:
    """Import every target and collect the ones that fail.

    Returns:
        list: One line per broken import.
    """
    broken = []
    for where, target, names in _imports():
        try:
            module = importlib.import_module(target)
            for name in names:
                if name != "*" and not hasattr(module, name):
                    importlib.import_module(f"{target}.{name}")
        except ImportError as exc:
            broken.append(f"{where} {target}: {exc}")
    return broken


def test_every_internal_import_resolves() -> None:
    """A wrong path inside a try block fails silently, so check them all.

    A clean interpreter is used because other tests put stand-in modules into
    ``sys.modules``.
    """
    completed = subprocess.run(
        [sys.executable, "-B", str(Path(__file__).resolve())],
        cwd=ROOT,
        env={**os.environ, "PYTHONPATH": str(ROOT)},
        capture_output=True,
        text=True,
        timeout=240,
    )
    assert completed.returncode == 0, completed.stdout[-4000:] + completed.stderr[-2000:]


def test_step4_outcome_keys_are_declared() -> None:
    """Undeclared keys are dropped between graph nodes."""
    for key in ("step4_status", "step4_llm_invoked", "step5_status"):
        assert key in FlowState.__annotations__


@pytest.mark.parametrize("key", ["step4_status", "step4_implementation_status"])
@pytest.mark.parametrize("status, outcome", [("ERROR", False), ("OK", True)])
def test_failed_step_is_not_checkpointed_as_success(monkeypatch, key: str, status: str, outcome: bool) -> None:
    """A step that reports ERROR must not be saved as successful.

    Args:
        monkeypatch: Pytest patcher.
        key: State key carrying the status.
        status: Status the step returns.
        outcome: Expected success flag.
    """
    saved = []

    class Checkpoints:
        """Record what would be saved."""

        def save_checkpoint(self, _step, _state, success_status):
            """Keep the flag.

            Args:
                _step: Step number.
                _state: Merged state.
                success_status: Flag under test.

            Returns:
                bool: Always True.
            """
            saved.append(success_status)
            return True

    monkeypatch.setattr(subgraph, "_get_checkpoint_manager", Checkpoints)
    monkeypatch.setattr(subgraph, "_get_metrics_collector", lambda: None)
    monkeypatch.setattr(subgraph, "_write_step_log", lambda *_a, **_k: None)
    monkeypatch.setattr(subgraph, "_write_telemetry", lambda *_a, **_k: None)
    monkeypatch.delenv("CLAUDE_DRY_RUN", raising=False)
    subgraph._run_step(4, "Implementation", lambda _state: {key: status}, {})
    assert saved == [outcome]


@pytest.mark.parametrize("status", ["SKIPPED", "UNAVAILABLE"])
def test_no_review_is_not_a_pass_and_is_not_retried(status: str) -> None:
    """Closure follows directly when there was nothing to review.

    Args:
        status: Step 5 status.
    """
    state = {"step5_status": status, "step5_review_passed": False}
    assert route_after_step5_review(state) == "sdlc_step6_issue_closure"


def test_orchestrator_imports_cleanly() -> None:
    """The graph factory is importable with every step wired."""
    assert orchestrator.create_flow_graph() is not None


@pytest.mark.parametrize("memory", [False, True])
def test_runtime_files_stay_out_of_the_install_directory(tmp_path: Path, monkeypatch, memory: bool) -> None:
    """Session logs live under the logs root and nothing lands beside the code.

    Args:
        tmp_path: Temporary framework home.
        monkeypatch: Pytest patcher.
        memory: Whether the global memory directory exists.
    """
    for name in ("SDLC_LOGS_DIR", "CLAUDE_LOGS_DIR", "SDLC_DATA_DIR", "AI_NATIVE_SDLC_ENGINE_DATA_DIR"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv("CLAUDE_WORKFLOW_ENGINE_DATA_DIR", raising=False)
    monkeypatch.setenv("SDLC_HOME", str(tmp_path))
    if memory:
        (tmp_path / "memory").mkdir()
    resolver = path_resolver.PathResolver()
    assert resolver.get_session_logs_dir() == tmp_path / "logs" / "sessions"
    assert resolver.get_data_dir().parent == tmp_path


if __name__ == "__main__":
    failures = _unresolved_imports()
    print("\n".join(failures))
    sys.exit(1 if failures else 0)
