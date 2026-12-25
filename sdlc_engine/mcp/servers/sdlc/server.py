"""Tools a Claude Code session calls. None of them calls an LLM."""

import contextlib
import sys
import uuid
from pathlib import Path

from sdlc_engine.mcp.servers.sdlc import catalog

try:
    from mcp.server.fastmcp import FastMCP
except ImportError:
    from mcp.server.mcpserver import MCPServer as FastMCP

server = FastMCP("sdlc")
_MAX_ITEMS = 30
_CHECKS = ("windows_path", "encoding")


def _project(project_root: str) -> Path:
    """Validate a project directory.

    Args:
        project_root: Directory given by the caller.

    Returns:
        Path: Resolved directory.

    Raises:
        ValueError: When it is missing, a filesystem root or the home directory.
    """
    path = Path(project_root).expanduser().resolve()
    if not path.is_dir():
        raise ValueError(f"not a directory: {path}")
    if path == Path(path.anchor) or path == Path.home().resolve():
        raise ValueError(f"give a project directory, not {path}")
    return path


def _run_checks(root: Path) -> dict:
    """Run both pre-flight checks.

    Args:
        root: Project directory.

    Returns:
        dict: State the fix step accepts.
    """
    from sdlc_engine.security.preflight_nodes import node_encoding_validation, node_windows_path_check

    state = {"project_root": str(root), "unicode_check": True, "session_id": f"mcp-{uuid.uuid4().hex[:12]}"}
    for node in (node_windows_path_check, node_encoding_validation):
        state.update(node(state))
    return state


def _summary(state: dict) -> dict:
    """Shrink check state to what the session needs.

    Args:
        state: State after the checks.

    Returns:
        dict: One entry per check, with any warnings even when it passed.
    """
    report = {}
    for name in _CHECKS:
        entry = {"ok": bool(state.get(f"{name}_check"))}
        if not entry["ok"]:
            entry["problem"] = str(state.get(f"{name}_check_error", ""))[:600]
            entry["auto_fixable"] = not state.get(f"{name}_manual_only", False)
            keys = [k for k in state if k.startswith(name) and k.endswith("_files") and state[k]]
            entry["files"] = sorted({str(item) for key in keys for item in state[key]})[:_MAX_ITEMS]
        warned = state.get(f"{name}_warnings")
        if warned:
            entry["warnings"] = warned[:_MAX_ITEMS]
            entry["warning_count"] = len(warned)
        report[name] = entry
    return report


@server.tool()
def check_project(project_root: str) -> dict:
    """Check a project for Windows backslash paths and encoding problems. Changes nothing.

    Args:
        project_root: Absolute path of the project.
    """
    with contextlib.redirect_stdout(sys.stderr):
        return _summary(_run_checks(_project(project_root)))


@server.tool()
def fix_project(project_root: str) -> dict:
    """Rewrite files to fix the problems check_project reports. Originals are backed up first.

    Args:
        project_root: Absolute path of the project.
    """
    with contextlib.redirect_stdout(sys.stderr):
        from sdlc_engine.security.preflight_recovery import fix_preflight_guard_issues

        root = _project(project_root)
        before = _run_checks(root)
        if all(before.get(f"{name}_check") for name in _CHECKS):
            return {"applied": [], "errors": [], "after": _summary(before)}
        result = fix_preflight_guard_issues(before)
        return {
            "applied": result.get("auto_fix_applied", [])[:_MAX_ITEMS],
            "errors": result.get("preflight_fix_errors", [])[:_MAX_ITEMS],
            "backup_session": before["session_id"],
            "after": _summary(_run_checks(root)),
        }


@server.tool()
def analyze_project(project_root: str, files: list[str] | None = None, task: str = "") -> dict:
    """Report complexity and, for the files about to change, what depends on them.

    Args:
        project_root: Absolute path of the project.
        files: Files about to change, relative to the project.
        task: What is about to be done.
    """
    with contextlib.redirect_stdout(sys.stderr):
        from sdlc_engine.analysis.call_graph_analyzer import analyze_impact_before_change
        from sdlc_engine.analysis.complexity_calculator import calculate_complexity

        root = _project(project_root)
        impact = analyze_impact_before_change(str(root), target_files=files or None, task_description=task)
        compact = {
            key: (value[:_MAX_ITEMS] if isinstance(value, list) else value)
            for key, value in (impact or {}).items()
            if isinstance(value, (str, int, float, bool, list, dict))
        }
        compact["totals"] = {key: len(value) for key, value in (impact or {}).items() if isinstance(value, list)}
        if "skipped_files_count" in compact:
            compact["totals"]["skipped_files"] = compact["skipped_files_count"]
        return {"complexity_1_to_10": calculate_complexity(str(root)), "impact": compact}


@server.tool()
def find_skills_and_agents(project_root: str, query: str = "", limit: int = 10) -> dict:
    """Search the user's skills and agents so the right ones can be read before a task.

    Args:
        project_root: Absolute path of the project.
        query: Words describing the task.
        limit: Most results of each kind.
    """
    root = _project(project_root)
    count = max(1, min(limit, _MAX_ITEMS))
    return {f"{kind}s": catalog.find(kind, root, query, count) for kind in ("skill", "agent")}


def main() -> None:
    """Serve over stdio."""
    server.run()


if __name__ == "__main__":
    main()
