"""Level 0 (Pre-Flight Sanity Guard) routing functions - Auto-fix enforcement conditional edges.

Extracted from orchestrator.py. Controls flow through Level 0 (Pre-Flight Sanity Guard) checks
and the user choice / retry loop.
"""

from typing import Literal

from sdlc_engine.shared.run_mode import is_read_only
from sdlc_engine.quality.runtime_verification.verifier import RuntimeVerifier

from .flow_state import FlowState, StepKeys
from .step_keys import MAX_PREFLIGHT_ATTEMPTS

_MAX_PREFLIGHT_ATTEMPTS = MAX_PREFLIGHT_ATTEMPTS


def route_after_preflight_guard(state: FlowState) -> Literal["ask_preflight_guard_fix", "level1_session"]:
    """Route based on Level 0 (Pre-Flight Sanity Guard) status.

    - If OK: go to Level 1 session loader (level1_session)
    - If FAILED: ask user for recovery (ask_preflight_guard_fix)
    - In a read-only run: go to level1_session, because the fix edits files
    """
    status = state.get(StepKeys.PREFLIGHT_STATUS, "FAILED")
    if status == "OK":
        _rv = RuntimeVerifier.get_instance()
        _rv_violations = _rv.check_level_transition("preflight_guard", "level1", state)
        if _rv_violations:
            import logging as _logging

            _logging.getLogger(__name__).warning(
                "[RuntimeVerifier] transition guard violations on preflight_guard->level1: %s",
                _rv_violations,
            )
        return "level1_session"
    manual_only = state.get("unicode_check", False) and all(
        state.get(f"{name}_check", False) or state.get(f"{name}_manual_only", False)
        for name in ("windows_path", "encoding")
    )
    stuck = is_read_only() or manual_only or state.get("preflight_no_progress", False)
    return "level1_session" if stuck else "ask_preflight_guard_fix"


def route_after_preflight_guard_user_choice(state: FlowState) -> Literal["fix_preflight_guard", "level1_session"]:
    """Route based on user choice for Level 0 (Pre-Flight Sanity Guard) failures.

    - 'auto-fix': Attempt fixes and retry Level 0 (Pre-Flight Sanity Guard)
    - 'skip': Continue to Level 1 (session_loader) anyway
    - default: Skip (user will fix manually)
    """
    choice = state.get(StepKeys.PREFLIGHT_USER_CHOICE, "skip")

    if choice == "auto-fix":
        retry_count = state.get(StepKeys.PREFLIGHT_RETRY_COUNT, 0)
        if retry_count <= _MAX_PREFLIGHT_ATTEMPTS:
            return "fix_preflight_guard"

    _rv = RuntimeVerifier.get_instance()
    _rv_violations = _rv.check_level_transition("preflight_guard", "level1", state)
    if _rv_violations:
        import logging as _logging

        _logging.getLogger(__name__).warning(
            "[RuntimeVerifier] transition guard violations on preflight_guard->level1: %s",
            _rv_violations,
        )

    return "level1_session"
