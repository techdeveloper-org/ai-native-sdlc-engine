"""Level 0 (Pre-Flight Sanity Guard) Auto-Fix check node functions.

Extracted from subgraphs/preflight_guard.py for modularity.
Windows-safe: ASCII only, no Unicode characters.

Contains:
- node_unicode_fix: Ensure UTF-8 output encoding on Windows
- node_encoding_validation: strict UTF-8 and compile check of the project's .py files
- node_windows_path_check: Forward slashes, no drive letters in paths
"""

import logging
import sys
import time
from pathlib import Path

from sdlc_engine.console_bootstrap import ensure_utf8_console
from sdlc_engine.routing.flow_state import FlowState
from sdlc_engine.security.encoding_scan import scan_project_encodings
from sdlc_engine.security.scan_utils import DEFAULT_SCAN_CAP, VENDOR_DIR_NAMES, iter_project_py_files
from sdlc_engine.security.unicode_scan import scan_bytes
from sdlc_engine.shared.logging.error_logger import ErrorLogger
from sdlc_engine.shared.logging.step_logger import write_level_log

_logger = logging.getLogger(__name__)

# The vendor prune list and the project file walk live in one place. This module
# previously carried its own copy, which drifted from the copy in
# ``encoding_scan`` whenever only one side was edited. The private name below is
# retained as an alias because ``preflight_recovery`` and the regression tests
# import it by that name.
_VENDOR_DIR_NAMES = VENDOR_DIR_NAMES
_iter_project_py_files = iter_project_py_files


# ============================================================================
# AUTO-FIX NODES
# ============================================================================


_TEXT_AUDIT_KEYS = {
    "line-ending": "unicode_mixed_line_endings",
    "control-char": "unicode_control_char_files",
    "bidi": "unicode_bidi_files",
    "lossy": "unicode_lossy_substitutions",
}
"""Recorded audit categories. ``zero-width`` findings are deliberately not recorded."""

_AUDIT_LABELS = {
    "unicode_mixed_line_endings": "Mixed line endings",
    "unicode_control_char_files": "Control characters",
    "unicode_bidi_files": "Bidirectional control characters",
    "unicode_lossy_substitutions": "Replacement characters",
}
_AUDIT_PATH_LIMIT = 5


def _audit_text_integrity(project_root: Path) -> tuple:
    """Collect report-only text-shape findings for the project's Python files.

    The findings never influence ``unicode_check``: no repair path exists for
    them, so failing on them would only burn the retry budget.

    Args:
        project_root: Root directory to scan.

    Returns:
        tuple: One sorted list of relative POSIX paths per audit state key, and
            True when files beyond the cap were left unaudited.
    """
    found = {key: [] for key in _TEXT_AUDIT_KEYS.values()}
    paths = list(iter_project_py_files(project_root, cap=DEFAULT_SCAN_CAP + 1))
    for path in paths[:DEFAULT_SCAN_CAP]:
        try:
            raw = path.read_bytes()
        except OSError as exc:
            _logger.warning("text audit skipped an unreadable file", extra={"file": path.name, "error": str(exc)})
            continue
        relative = path.relative_to(project_root).as_posix()
        for category in scan_bytes(raw).categories():
            if category in _TEXT_AUDIT_KEYS:
                found[_TEXT_AUDIT_KEYS[category]].append(relative)
    return found, len(paths) > DEFAULT_SCAN_CAP


def _report_text_audit(found: dict, truncated: bool) -> None:
    """Print one warning per non-empty audit category, and one for truncation.

    Non-printable characters in a path, such as bidirectional controls, are
    escaped so a file name cannot disguise the warning.

    Args:
        found: Relative paths per audit state key.
        truncated: True when the file cap left files unaudited.
    """
    for key, paths in found.items():
        if not paths:
            continue
        shown = ", ".join(
            "".join(char if char.isprintable() else ascii(char)[1:-1] for char in path)
            for path in paths[:_AUDIT_PATH_LIMIT]
        )
        more = len(paths) - _AUDIT_PATH_LIMIT
        if more > 0:
            shown += f" (and {more} more)"
        print(f"[LEVEL 0] {_AUDIT_LABELS[key]} (warning only) in {len(paths)} file(s): {shown}", file=sys.stderr)
    if truncated:
        print(
            f"[LEVEL 0] Text audit truncated (warning only): only the first {DEFAULT_SCAN_CAP} "
            "Python files were audited",
            file=sys.stderr,
        )


def node_unicode_fix(state: FlowState) -> dict:
    """Configure the console for UTF-8 and audit project text integrity.

    On Windows, ensures sys.stdout and sys.stderr are UTF-8 encoded. On every
    platform, records report-only text-shape findings.

    Args:
        state: FlowState

    Returns:
        Updated state with unicode_check result
    """
    _step_start = time.time()
    session_id = state.get("session_id")
    log_base_dir = state.get("log_base_dir") or state.get("backup_base_dir") or state.get("log_dir")
    logger = ErrorLogger(session_id, log_base_dir=log_base_dir) if session_id else None

    _logger.debug("[L0 UNICODE FIX] state['project_root'] at entry: '%s'", state.get("project_root", "MISSING"))
    updates = {}
    try:
        project_root_raw = state.get("project_root", ".")
        _pr = Path(project_root_raw)
        if not _pr.exists() or not _pr.is_dir():
            _logger.warning("project_root '%s' does not exist, skipping unicode check", _pr)
            updates["unicode_check"] = True
            updates["unicode_check_error"] = None
            write_level_log(state, "level-minus1", "unicode-fix", "SKIP", time.time() - _step_start, updates)
            return updates

        console = ensure_utf8_console() if sys.platform == "win32" else None
        supported = console is None or console.supported
        updates["unicode_check"] = supported
        updates["unicode_check_error"] = None if supported else console.detail
        updates["unicode_stdout_encoding"] = (
            console.stdout_encoding if console else str(getattr(sys.stdout, "encoding", "unknown"))
        )
        updates["unicode_stderr_encoding"] = (
            console.stderr_encoding if console else str(getattr(sys.stderr, "encoding", "unknown"))
        )
        updates["unicode_errors_policy"] = (
            console.errors_policy if console else str(getattr(sys.stdout, "errors", "unknown"))
        )
        if console and console.supported and not console.already_configured:
            existing = state.get("auto_fix_applied") or []
            updates["auto_fix_applied"] = list(existing) + ["Unicode UTF-8 encoding"]

        try:
            found, truncated = _audit_text_integrity(_pr)
            updates.update(found)
            _report_text_audit(found, truncated)
        except Exception as audit_error:  # noqa: BLE001
            _logger.warning("report-only text audit failed", extra={"error": str(audit_error)})

        logger and logger.log_validation_result(
            "Level 0 (Pre-Flight Sanity Guard)",
            "Unicode UTF-8 Fix",
            supported,
            console.detail if console else "Not Windows platform",
        )
        write_level_log(
            state, "level-minus1", "unicode-fix", "OK" if supported else "FAILED", time.time() - _step_start, updates
        )
        return updates

    except Exception as e:
        updates["unicode_check"] = False
        updates["unicode_check_error"] = str(e)
        logger and logger.log_error(
            "Level 0 (Pre-Flight Sanity Guard)",
            str(e),
            severity="ERROR",
            error_type="UnicodeError",
            recovery_action="Will retry with auto-fix",
        )
        _logger.debug("[L0 UNICODE FIX] Returning (exception): %s", list(updates.keys()))
        write_level_log(state, "level-minus1", "unicode-fix", "FAILED", time.time() - _step_start, None, str(e))
        return updates


def node_encoding_validation(state: FlowState) -> dict:
    """Check the project's .py files for encoding defects.

    Applies version 3.0.0 of the Encoding Validation & Strict UTF-8 Integrity
    Policy: UTF-8 decoding, no Byte Order Mark, no null bytes and no character
    that stops a file compiling. Strings and comments are left alone. A
    typographic quote on the line Python reports for an unterminated string is
    listed in ``encoding_warnings`` and never fails the check.

    Args:
        state: FlowState containing session and project context.

    Returns:
        dict: Granular state updates for encoding validation results.
    """
    _step_start = time.time()
    session_id = state.get("session_id")
    log_base_dir = state.get("log_base_dir") or state.get("backup_base_dir") or state.get("log_dir")
    logger = ErrorLogger(session_id, log_base_dir=log_base_dir) if session_id else None
    updates = {}
    try:
        project_root = Path(state.get("project_root", "."))
        if not project_root.exists() or not project_root.is_dir():
            _logger.warning("project_root '%s' does not exist, skipping encoding check", project_root)
            updates["encoding_check"] = True
            updates["encoding_check_error"] = None
            updates["encoding_bom_files"] = []
            updates["encoding_non_utf8_files"] = []
            updates["encoding_disruptive_files"] = []
            updates["encoding_nonascii_files"] = []
            updates["encoding_warnings"] = []
            write_level_log(state, "level-minus1", "encoding-validation", "SKIP", time.time() - _step_start, updates)
            return updates

        scan_result = scan_project_encodings(project_root)

        updates["encoding_check"] = scan_result.encoding_check
        updates["encoding_check_error"] = scan_result.encoding_check_error
        updates["encoding_manual_only"] = scan_result.manual_only
        updates["encoding_warnings"] = scan_result.quote_warnings
        updates["encoding_bom_files"] = scan_result.bom_files
        updates["encoding_non_utf8_files"] = scan_result.non_utf8_files
        updates["encoding_disruptive_files"] = scan_result.disruptive_files
        updates["encoding_nonascii_files"] = scan_result.non_utf8_files + scan_result.disruptive_files

        if not scan_result.encoding_check:
            logger and logger.log_validation_result(
                "Level 0 (Pre-Flight Sanity Guard)",
                "Strict UTF-8 & Token Cleanliness",
                False,
                scan_result.encoding_check_error or "Encoding validation violations detected",
            )
        else:
            logger and logger.log_validation_result(
                "Level 0 (Pre-Flight Sanity Guard)",
                "Strict UTF-8 & Token Cleanliness",
                True,
                f"All {scan_result.scanned_files_count} Python files strictly valid UTF-8 and token-clean",
            )

        write_level_log(
            state,
            "level-minus1",
            "encoding-validation",
            "OK" if scan_result.encoding_check else "FAILED",
            time.time() - _step_start,
            updates,
        )
        return updates

    except Exception as e:
        updates["encoding_check"] = False
        updates["encoding_check_error"] = str(e)
        updates["encoding_bom_files"] = []
        updates["encoding_non_utf8_files"] = []
        updates["encoding_disruptive_files"] = []
        updates["encoding_nonascii_files"] = []
        updates["encoding_warnings"] = []
        logger and logger.log_error(
            "Level 0 (Pre-Flight Sanity Guard)",
            str(e),
            severity="ERROR",
            error_type="EncodingValidationError",
            recovery_action="Will retry with auto-fix",
        )
        write_level_log(state, "level-minus1", "encoding-validation", "FAILED", time.time() - _step_start, None, str(e))
        return updates


def node_windows_path_check(state: FlowState) -> dict:
    """Find hardcoded Windows drive paths in the project's Python files.

    Runs on every platform. Backslash drive paths fail the check. Forward-slash
    drive paths, and literals that may hold an eaten backslash but read like
    ordinary text, are warnings: logged, listed in ``windows_path_warnings`` and
    never a failure.

    Args:
        state: FlowState

    Returns:
        Updated state with windows_path_check result (only changed fields)
    """
    _step_start = time.time()
    session_id = state.get("session_id")
    log_base_dir = state.get("log_base_dir") or state.get("backup_base_dir") or state.get("log_dir")
    logger = ErrorLogger(session_id, log_base_dir=log_base_dir) if session_id else None
    updates = {}
    try:
        project_root = Path(state.get("project_root", "."))
        if not project_root.exists() or not project_root.is_dir():
            _logger.warning("project_root '%s' does not exist, skipping path check", project_root)
            updates["windows_path_check"] = True
            updates["windows_path_check_error"] = None
            updates["windows_path_violating_files"] = []
            updates["windows_path_warnings"] = []
            write_level_log(state, "level-minus1", "windows-path-check", "SKIP", time.time() - _step_start, updates)
            return updates

        from sdlc_engine.security.path_scan import (
            ambiguous_escape_lines,
            analyze_source,
            forward_slash_lines,
            is_advisory_file,
        )
        from sdlc_engine.security.scan_utils import PATH_SCAN_CAP

        _path_files = list(_iter_project_py_files(project_root, cap=PATH_SCAN_CAP + 1))
        truncated = len(_path_files) > PATH_SCAN_CAP
        issues = []
        any_fixable = False
        warned = []
        for py_file in _path_files[:PATH_SCAN_CAP]:
            try:
                rel = py_file.resolve().relative_to(project_root.resolve()).as_posix()
            except (ValueError, RuntimeError, OSError):
                rel = py_file.as_posix()
            try:
                raw = py_file.read_bytes()
                content = raw.decode("utf-8-sig", errors="replace")
                findings = analyze_source(content)
                for label, lines in (
                    ("Forward-slash drive path", forward_slash_lines(content)),
                    ("Possible path with a backslash eaten by an escape", ambiguous_escape_lines(content)),
                ):
                    for line in lines:
                        warned.append(f"{label}: {rel}:{line}")
                        _logger.warning("%s (warning only): %s:%d", label, rel, line)
                if not findings:
                    continue
                if is_advisory_file(rel):
                    _logger.warning("Windows path in test file (not auto-fixed): %s:%d", rel, findings[0].line)
                    continue
                issues.append(rel)
                decodes = "\ufffd" not in content or "\ufffd".encode("utf-8") in raw
                any_fixable = any_fixable or (decodes and any(f.fixable for f in findings))
                for finding in findings:
                    if not finding.fixable:
                        _logger.warning("Windows path needs a manual fix: %s:%d %s", rel, finding.line, finding.reason)
            except OSError as exc:
                _logger.warning("Windows path check could not read %s: %s", py_file, exc)
                if not is_advisory_file(rel):
                    issues.append(rel)

        updates["windows_path_violating_files"] = issues
        updates["windows_path_warnings"] = warned
        updates["windows_path_manual_only"] = bool(issues or truncated) and not any_fixable
        if issues or truncated:
            updates["windows_path_check"] = False
            problems = [f"Backslash paths found: {', '.join(issues[:2])}"] if issues else []
            if truncated:
                problems.append(f"Scan truncated at {PATH_SCAN_CAP} Python files; the rest are unchecked")
            updates["windows_path_check_error"] = ". ".join(problems)
            logger and logger.log_validation_result(
                "Level 0 (Pre-Flight Sanity Guard)", "Windows path handling", False, updates["windows_path_check_error"]
            )
        else:
            updates["windows_path_check"] = True
            updates["windows_path_check_error"] = None
            updates["windows_path_violating_files"] = []
            logger and logger.log_validation_result(
                "Level 0 (Pre-Flight Sanity Guard)", "Windows path handling", True, "No backslash paths found"
            )

        write_level_log(
            state,
            "level-minus1",
            "windows-path-check",
            "OK" if updates.get("windows_path_check") else "FAILED",
            time.time() - _step_start,
            updates,
        )
        return updates

    except Exception as e:
        updates["windows_path_check"] = False
        updates["windows_path_check_error"] = str(e)
        logger and logger.log_error(
            "Level 0 (Pre-Flight Sanity Guard)",
            str(e),
            severity="ERROR",
            error_type="WindowsPathCheckError",
            recovery_action="Will retry with auto-fix",
        )
        write_level_log(state, "level-minus1", "windows-path-check", "FAILED", time.time() - _step_start, None, str(e))
        return updates
