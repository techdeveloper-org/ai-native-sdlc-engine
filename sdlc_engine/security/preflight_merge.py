"""Level 0 (Pre-Flight Sanity Guard) merge node and constants.

Extracted from subgraphs/preflight_guard.py for modularity.
Windows-safe: ASCII only, no Unicode characters.

Contains:
- MAX_PREFLIGHT_ATTEMPTS: Maximum retry attempts for Level 0 (Pre-Flight Sanity Guard) checks
- preflight_guard_merge_node: Merge results from all Level 0 (Pre-Flight Sanity Guard) checks
"""

import logging
import os
import sys
import time

from sdlc_engine.shared.run_mode import is_read_only
from sdlc_engine.routing.flow_state import FlowState
from sdlc_engine.routing.step_keys import MAX_PREFLIGHT_ATTEMPTS  # noqa: F401
from sdlc_engine.shared.logging.error_logger import ErrorLogger
from sdlc_engine.shared.logging.step_logger import write_level_log

_logger = logging.getLogger(__name__)


# ============================================================================
# MERGE NODE
# ============================================================================


def preflight_guard_merge_node(state: FlowState) -> dict:
    """Merge results from all Level 0 (Pre-Flight Sanity Guard) checks with comprehensive logging.

    Determines overall Level 0 (Pre-Flight Sanity Guard) status based on individual checks:
    - All passed: OK (GO TO LEVEL 1)
    - Any failed: Check if user chose auto-fix
      -- If auto-fix: GO TO RETRY (with max 3 attempts)
      -- If skip: GO TO LEVEL 1 anyway (not recommended)
    - Fatal failure: Exceeded max attempts, force continue with warning

    Args:
        state: FlowState with all checks complete

    Returns:
        Updated state with preflight_status
    """
    _step_start = time.time()
    session_id = state.get("session_id")
    log_base_dir = state.get("log_base_dir") or state.get("backup_base_dir")
    logger = ErrorLogger(session_id, log_base_dir=log_base_dir) if session_id else None

    _logger.debug("[L0 MERGE] state['project_root'] at entry: '%s'", state.get("project_root", "MISSING"))

    unicode_ok = state.get("unicode_check", False)
    encoding_ok = state.get("encoding_check", False)
    windows_path_ok = state.get("windows_path_check", False)

    updates = {}

    if unicode_ok and encoding_ok and windows_path_ok:
        updates["preflight_status"] = "OK"
        updates["auto_fix_complete"] = True
        updates["preflight_guard_errors"] = []
        logger and logger.log_validation_result("Level 0 (Pre-Flight Sanity Guard)", "All checks passed", True)
    else:
        updates["preflight_status"] = "FAILED"
        updates["auto_fix_complete"] = False

        # Return only NEW errors for this merge pass.
        # The FlowState 'errors' field uses a _merge_lists reducer that appends
        # incoming lists onto the accumulated state list.  If we read the existing
        # state["errors"] here and re-return them we would double-count every entry
        # on each retry cycle.  Always return only the freshly generated entries.
        new_errors = []

        if not unicode_ok:
            error_msg = state.get("unicode_check_error", "Unknown error")
            new_errors.append(f"Unicode check failed: {error_msg}")
            logger and logger.log_validation_result(
                "Level 0 (Pre-Flight Sanity Guard)", "Unicode UTF-8 Fix", False, error_msg
            )

        if not encoding_ok:
            error_msg = state.get("encoding_check_error", "Unknown error")
            new_errors.append(f"Encoding check failed: {error_msg}")
            logger and logger.log_validation_result(
                "Level 0 (Pre-Flight Sanity Guard)", "Strict UTF-8 & Token Cleanliness", False, error_msg
            )

        if not windows_path_ok:
            error_msg = state.get("windows_path_check_error", "Unknown error")
            new_errors.append(f"Windows path check failed: {error_msg}")
            logger and logger.log_validation_result(
                "Level 0 (Pre-Flight Sanity Guard)", "Windows path handling", False, error_msg
            )

        for line in new_errors:
            print(f"[LEVEL 0] {line}", file=sys.stderr)

        if new_errors:
            updates["errors"] = new_errors
            updates["preflight_guard_errors"] = new_errors

    existing_durations = dict(state.get("level_durations", {}))
    existing_durations["preflight_guard"] = round((time.time() - _step_start) * 1000, 1)
    updates["level_durations"] = existing_durations

    _logger.debug("[L0 MERGE] Returning: %s", list(updates.keys()))
    write_level_log(
        state,
        "level-minus1",
        "merge",
        updates.get("preflight_status", "FAILED"),
        time.time() - _step_start,
        updates,
    )
    return updates


def _preflight_summary(state: FlowState) -> str:
    """Describe what Level 0 could not fix.

    Args:
        state: Flow state after the last pre-flight pass.

    Returns:
        str: One line per failing check, followed by the fix errors.
    """
    lines = [f"  - {error}" for error in state.get("preflight_guard_errors") or []]
    lines += [f"  - {error}" for error in state.get("preflight_fix_errors") or []]
    return "[LEVEL 0] These problems need a person:\n" + "\n".join(lines or ["  - see the log"])


def preflight_guard_escalate_node(state: FlowState) -> dict:
    """Hand unresolved pre-flight failures to a person before Level 1 starts.

    With a terminal the person chooses to continue or abort, unless they already
    chose to skip. Without one the run continues, or stops when
    ``SDLC_STRICT_PREFLIGHT=1``. The summary is also appended to
    ``GITHUB_STEP_SUMMARY`` when that is set.

    Args:
        state: Flow state leaving Level 0.

    Returns:
        dict: ``preflight_status`` set to ``BLOCKED`` to stop the run, else nothing.
    """
    if state.get("preflight_status") == "OK":
        return {}

    summary = _preflight_summary(state)
    if is_read_only():
        summary += "\n[LEVEL 0] This is a read-only plan run, so nothing was auto-fixed."
    print(summary, file=sys.stderr)
    step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        try:
            with open(step_summary, "a", encoding="utf-8") as handle:
                handle.write(summary + "\n")
        except OSError:
            logging.getLogger(__name__).warning("Could not write the CI step summary", exc_info=True)

    interactive = not os.environ.get("CI") and sys.stdin.isatty() and sys.stdout.isatty()
    if interactive:
        if state.get("preflight_user_choice") == "skip":
            return {}
        try:
            abort = input("Continue anyway, or abort? [continue/abort]: ").strip().lower() == "abort"
        except (EOFError, KeyboardInterrupt):
            abort = True
    else:
        abort = os.environ.get("SDLC_STRICT_PREFLIGHT") == "1"

    if not abort:
        return {}
    print("[LEVEL 0] Run stopped. Fix the files above and run again.", file=sys.stderr)
    return {"preflight_status": "BLOCKED"}


def route_after_preflight_guard_escalate(state: FlowState) -> str:
    """Stop a blocked run; otherwise start Level 1.

    Args:
        state: Flow state after escalation.

    Returns:
        str: ``sdlc_output`` when blocked, else ``level1_session``.
    """
    return "sdlc_output" if state.get("preflight_status") == "BLOCKED" else "level1_session"
