"""Level 0 (Pre-Flight Sanity Guard) Auto-Fix recovery and interactive fix functions.

Extracted from subgraphs/preflight_guard.py for modularity.
Windows-safe: ASCII only, no Unicode characters.

Contains:
- _load_failure_kb: Load Failure Prevention KB from policy file
- ask_preflight_guard_fix: Interactive user prompt for fix decisions
- fix_preflight_guard_issues: Auto-fix Level 0 (Pre-Flight Sanity Guard) issues with backup & validation
"""

import codecs
import logging
import os
import stat
import sys
import threading
import uuid
from pathlib import Path
from typing import List, Optional

from sdlc_engine.console_bootstrap import ensure_utf8_console
from sdlc_engine.routing.flow_state import FlowState
from sdlc_engine.security.encoding_scan import UTF8_BOM, safe_rewrite, scan_file, scan_project_encodings, strip_boms
from sdlc_engine.security.path_scan import is_advisory_file
from sdlc_engine.security.scan_utils import is_within
from sdlc_engine.session.backup_manager import BackupManager, is_safe_session_id
from sdlc_engine.shared.logging.error_logger import ErrorLogger, open_error_logger

from .preflight_merge import MAX_PREFLIGHT_ATTEMPTS

_logger = logging.getLogger(__name__)


class _UnavailableBackup:
    """Stand-in that refuses every backup, so no file is rewritten."""

    def backup_file(self, *_args) -> bool:
        """Report that no backup was taken.

        Args:
            *_args: Ignored backup details.

        Returns:
            bool: Always False.
        """
        return False


def _atomic_write_text(file_path: Path, content: str, encoding: str = "utf-8") -> None:
    """Atomically write text content using a temporary sibling file and atomic rename.

    Args:
        file_path: Target path to write to.
        content: String content to write.
        encoding: Text encoding to use.

    Raises:
        OSError: If temporary file creation or atomic replacement fails.
    """
    token = f"{os.getpid()}_{threading.get_ident()}_{uuid.uuid4().hex[:8]}"
    tmp_file = file_path.with_name(f".{file_path.name}.tmp.{token}")
    try:
        tmp_file.write_text(content, encoding=encoding, newline="")
        os.replace(tmp_file, file_path)
    except Exception:
        if tmp_file.exists():
            try:
                tmp_file.unlink()
            except OSError:
                pass
        raise


def _atomic_write_bytes(file_path: Path, data: bytes) -> None:
    """Atomically write binary content using a temporary sibling file and atomic rename.

    Args:
        file_path: Target path to write to.
        data: Raw binary byte content to write.

    Raises:
        OSError: If temporary file creation or atomic replacement fails.
    """
    token = f"{os.getpid()}_{threading.get_ident()}_{uuid.uuid4().hex[:8]}"
    tmp_file = file_path.with_name(f".{file_path.name}.tmp.{token}")
    try:
        tmp_file.write_bytes(data)
        if os.name != "nt" and file_path.exists():
            os.chmod(tmp_file, stat.S_IMODE(file_path.stat().st_mode))
        os.replace(tmp_file, file_path)
    except Exception:
        if tmp_file.exists():
            try:
                tmp_file.unlink()
            except OSError:
                pass
        raise


def _is_link(path: str) -> bool:
    """Report whether ``path`` is a symlink or a Windows junction.

    Other reparse points, such as cloud-storage placeholders, are ordinary files
    for this purpose and are not treated as links.

    Args:
        path: Filesystem path to test.

    Returns:
        bool: True when writing through ``path`` could land somewhere else.
    """
    if os.path.islink(path):
        return True
    try:
        tag = getattr(os.lstat(path), "st_reparse_tag", 0)
    except OSError:
        return False
    return tag == 0xA0000003


def _resolve_in_root(file_str: str, project_root: Path, fix_errors: List[str]) -> Optional[Path]:
    """Turn a path taken from flow state into a path that is safe to write.

    This is the only constructor of writable paths in this module. A target
    outside the root, reached through a link, or not a regular file is refused
    and reported. A missing file is skipped without an error.

    Args:
        file_str: Relative or absolute path recorded by a scan.
        project_root: Directory the target must stay inside.
        fix_errors: Receives one message for each refused target.

    Returns:
        Optional[Path]: The writable path, or None when it must not be touched.
    """
    target = Path(file_str)
    if not target.is_absolute():
        target = project_root / target

    reason = None
    if not is_within(project_root, target):
        reason = "outside the project root"
    else:
        root_abs = os.path.abspath(project_root)
        current = os.path.abspath(target)
        while os.path.normcase(current) != os.path.normcase(root_abs):
            parent = os.path.dirname(current)
            if parent == current or _is_link(current):
                reason = "reached through a link or a non-canonical root path"
                break
            current = parent

    if reason is None:
        if not target.exists():
            return None
        if not target.is_file():
            reason = "not a regular file"

    if reason is None:
        return target
    _logger.error("auto-fix refused a target", extra={"file": target.name, "reason": reason})
    fix_errors.append(f"Refused to modify {target.name}: {reason}")
    return None


def _safe_rel_path(file_path: Path, root: Path) -> str:
    """Safely return POSIX relative path string without flattening to filename.

    Attempts standard relative path resolution against root. If root resolution
    fails across different drive roots or disjoint paths, attempts unresolved
    relative computation before falling back to full POSIX path.

    Args:
        file_path: Target path to format.
        root: Root directory to make path relative to.

    Returns:
        str: POSIX formatted path relative to root, or full POSIX path on failure.
    """
    try:
        return file_path.resolve().relative_to(root.resolve()).as_posix()
    except (ValueError, RuntimeError):
        try:
            return file_path.relative_to(root).as_posix()
        except (ValueError, RuntimeError):
            return file_path.as_posix()


# ============================================================================
# FAILURE PREVENTION KB
# ============================================================================


def _load_failure_kb(project_root_str="."):
    """Load Failure Prevention KB from common-failures-prevention.md.

    Parses Signature -> Prevention Strategy pairs from the KB policy file.
    Returns list of dicts: [{signature, prevention, category}].

    Fail-open: returns empty list on any error.
    """
    try:
        import re

        candidate_paths = [
            Path(__file__).parent.parent
            / "sdlc_pipeline"
            / "policies"
            / "failure-prevention"
            / "common-failures-prevention.md",
            Path(project_root_str) / "policies" / "common-failures-prevention.md",
            Path(project_root_str)
            / "policies"
            / "03-execution-system"
            / "failure-prevention"
            / "common-failures-prevention.md",
        ]
        kb_path = None
        for p in candidate_paths:
            if p.is_file():
                kb_path = p
                break
        if not kb_path:
            return []

        content = kb_path.read_text(encoding="utf-8", errors="replace")

        entries = []
        sig_pattern = re.compile(
            r"(?:\*\*Signature[:\s]*\*\*|^\s*Signature[:\s]*)\s*\"?([^\n\r\"]+)\"?",
            re.MULTILINE | re.IGNORECASE,
        )
        prev_pattern = re.compile(
            r"(?:\*\*Prevention\s*(?:Strategy)?[:\s]*\*\*|^\s*Prevention\s*(?:Strategy)?[:\s]*)\s*(.+?)(?:\n|\r)",
            re.MULTILINE | re.IGNORECASE,
        )

        signatures = sig_pattern.findall(content)
        preventions = prev_pattern.findall(content)

        for i, sig in enumerate(signatures):
            prevention = preventions[i].strip() if i < len(preventions) else ""
            entries.append(
                {
                    "signature": sig.strip(),
                    "prevention": prevention,
                    "category": "auto-fix",
                }
            )

        return entries
    except Exception as exc:
        _logger.warning("[LEVEL 0 (PRE-FLIGHT SANITY GUARD) KB] Failed to load failure KB: %s", exc)
        return []


# ============================================================================
# INTERACTIVE RECOVERY NODES
# ============================================================================


def ask_preflight_guard_fix(state: FlowState) -> dict:
    """Ask user what to do when Level 0 (Pre-Flight Sanity Guard) checks fail.

    Shows specific PASS/FAIL for each check and offers:
    - "auto-fix": Attempt to fix issues, retry (max 3 times)
    - "skip": Continue anyway (not recommended)

    After 3 attempts no further fix is run and the run leaves the retry loop;
    the escalation gate after it can still block the run in strict mode.

    Without a terminal "auto-fix" is selected without asking. At the prompt an
    unrecognised answer, end of input or a read error also selects "auto-fix",
    which rewrites files, and prints a warning to stderr.

    ``KeyboardInterrupt`` gets the same fallback, but only reaches this function
    when the graph runs without the CLI's SIGINT handler. Through the CLI,
    Ctrl-C is handled by that handler and is never an answer.

    Args:
        state: FlowState with failed checks

    Returns:
        Updated state with user choice and attempt tracking
    """
    attempt = state.get("preflight_retry_count", 0) + 1

    if attempt > MAX_PREFLIGHT_ATTEMPTS:
        session_id = state.get("session_id")
        log_base_dir = state.get("log_base_dir") or state.get("backup_base_dir")
        logger = open_error_logger(session_id, log_base_dir)

        _logger.error(
            "[LEVEL 0 (PRE-FLIGHT SANITY GUARD)] FATAL: MAX ATTEMPTS REACHED (%d/%d)",
            attempt,
            MAX_PREFLIGHT_ATTEMPTS,
        )
        _logger.warning("[LEVEL 0 (PRE-FLIGHT SANITY GUARD)] Continuing to Level 1 despite unresolved checks...")
        if sys.stdout.isatty():
            sys.stdout.write(
                f"\n[LEVEL 0 (PRE-FLIGHT SANITY GUARD)] [ERROR] FATAL: MAX ATTEMPTS REACHED ({attempt}/{MAX_PREFLIGHT_ATTEMPTS})\n"
            )
            sys.stdout.write("[LEVEL 0 (PRE-FLIGHT SANITY GUARD)] Continuing to Level 1 despite unresolved checks...\n")

        logger and logger.log_error(
            "Level 0 (Pre-Flight Sanity Guard)",
            f"Max {MAX_PREFLIGHT_ATTEMPTS} retry attempts exceeded",
            severity="CRITICAL",
            error_type="FatalError",
            recovery_action="Force continue to Level 1",
        )
        logger and logger.save_audit_trail()

        return {
            "preflight_user_choice": "force_continue",
            "preflight_retry_count": attempt,
            "preflight_max_attempts_reached": True,
            "preflight_fatal_failure": True,
            "auto_fix_complete": False,
        }

    failed_checks = []
    if not state.get("unicode_check"):
        failed_checks.append("  [FAIL] Unicode UTF-8 encoding: " + state.get("unicode_check_error", "Failed"))
    else:
        failed_checks.append("  [PASS] Unicode UTF-8 encoding: PASS")

    if not state.get("encoding_check"):
        encoding_msg = state.get("encoding_check_error", "Failed")
        bom_files = state.get("encoding_bom_files") or []
        disruptive_files = state.get("encoding_disruptive_files") or []
        non_utf8_files = state.get("encoding_non_utf8_files") or []
        how = "MANUAL REVIEW REQUIRED" if state.get("encoding_manual_only") else "auto-fixable"

        encoding_lines = [f"  [FAIL] Strict UTF-8 & Token Cleanliness: {encoding_msg}"]
        if bom_files:
            sample = ", ".join(bom_files[:3])
            suffix = f" ... and {len(bom_files) - 3} more" if len(bom_files) > 3 else ""
            encoding_lines.append(f"         * UTF-8 BOM headers ({len(bom_files)} files, {how}): {sample}{suffix}")
        if disruptive_files:
            sample = ", ".join(disruptive_files[:3])
            suffix = f" ... and {len(disruptive_files) - 3} more" if len(disruptive_files) > 3 else ""
            encoding_lines.append(
                f"         * Disruptive syntax tokens ({len(disruptive_files)} files, {how}): {sample}{suffix}"
            )
        if non_utf8_files:
            sample = ", ".join(non_utf8_files[:3])
            suffix = f" ... and {len(non_utf8_files) - 3} more" if len(non_utf8_files) > 3 else ""
            encoding_lines.append(
                f"         * Corrupt/binary/null bytes ({len(non_utf8_files)} files, MANUAL REVIEW REQUIRED): {sample}{suffix}"
            )
        failed_checks.append("\n".join(encoding_lines))
    else:
        failed_checks.append("  [PASS] Strict UTF-8 & Token Cleanliness: PASS")

    if not state.get("windows_path_check"):
        failed_checks.append("  [FAIL] Windows path handling: " + state.get("windows_path_check_error", "Failed"))
    else:
        failed_checks.append("  [PASS] Windows path handling: PASS")

    kb_suggestions = []
    kb_loaded = False
    try:
        project_root = state.get("project_root", ".")
        kb_entries = _load_failure_kb(project_root)
        kb_loaded = len(kb_entries) > 0
        if kb_entries:
            for check_msg in failed_checks:
                if "PASS" in check_msg:
                    continue
                for entry in kb_entries:
                    sig_words = entry["signature"].lower().split()
                    if any(w in check_msg.lower() for w in sig_words if len(w) > 3):
                        kb_suggestions.append(entry)
    except Exception as exc:
        _logger.debug("recovery: KB suggestion matching failed (fail-open): %s", exc)

    message = f"\n[LEVEL 0 (PRE-FLIGHT SANITY GUARD)] VALIDATION CHECKS ({attempt}/{MAX_PREFLIGHT_ATTEMPTS}):\n"
    message += "\n".join(failed_checks)

    if kb_suggestions:
        message += "\n\n  KB SUGGESTIONS:\n"
        seen = set()
        for kb in kb_suggestions:
            sig = kb.get("signature", "")
            if sig not in seen:
                seen.add(sig)
                message += "    -> %s: %s\n" % (sig, kb.get("prevention", ""))

    message += "\n\nOPTIONS:\n"
    message += "  1. auto-fix   -> Attempt repair + retry\n"
    message += "  2. skip       -> Continue anyway (NOT RECOMMENDED)\n"
    message += "Any other answer or end of input selects auto-fix, which rewrites files.\n"

    user_choice = "auto-fix"
    if sys.stdin.isatty() and sys.stdout.isatty():
        sys.stdout.write(message + "\n")
        defaulted = None
        try:
            user_choice = input("\nYour choice [auto-fix/skip] (anything else selects auto-fix): ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            defaulted = "Input was interrupted"
        except Exception as e:
            defaulted = f"Input could not be read ({e})"
        else:
            if user_choice not in ("auto-fix", "skip"):
                defaulted = "Answer not recognised"
        if defaulted:
            user_choice = "auto-fix"
            print(f"[LEVEL 0] WARNING: {defaulted}; selecting auto-fix, which rewrites files", file=sys.stderr)
    else:
        _logger.info(
            "[LEVEL 0 (PRE-FLIGHT SANITY GUARD)] Running in non-interactive / hook context; auto-defaulting to auto-fix"
        )

    return {
        "preflight_user_choice": user_choice,
        "preflight_retry_count": attempt,
        "preflight_failed_checks": failed_checks,
        "failure_kb_loaded": kb_loaded,
        "failure_kb_suggestions": kb_suggestions,
        "auto_fix_complete": False,
    }


def fix_preflight_guard_issues(state: FlowState) -> dict:
    """Auto-fix Level 0 (Pre-Flight Sanity Guard) issues with transactional backup and rollback.

    Attempts automated remediation for:
    1. Unicode UTF-8 output encoding reconfiguration on Windows environments.
    2. Strict UTF-8 integrity and token cleanliness per Policy #2 (v3.0.0):
       - Leading UTF-8 BOMs are removed.
       - A non-breaking space (U+00A0 or U+202F) that stops a file compiling is
         replaced with a space, outside indentation and only if the file then
         compiles. Smart quotes, zero-width and other characters are never changed.
       - Every rewrite is backed up first, fail-closed, written atomically,
         verified, and restored if verification fails.
       - Null bytes and non-UTF-8 bytes are left for manual review.
    3. Windows backslash drive paths in comments converted to forward slashes, on every platform.

    Args:
        state: FlowState containing preflight verification results and project context.

    Returns:
        dict: Updated FlowState mapping with applied remediation details, error logs,
            retry status, and synchronized encoding integrity state keys.
    """

    session_id = state.get("session_id")
    if not is_safe_session_id(session_id):
        session_id = f"preflight-{uuid.uuid4().hex[:12]}"
    backup_base_dir = state.get("backup_base_dir")
    log_base_dir = state.get("log_base_dir") or backup_base_dir
    try:
        logger = ErrorLogger(session_id, log_base_dir=log_base_dir)
        backup = BackupManager(session_id, backup_base_dir=backup_base_dir)
    except OSError:
        _logger.error("Backup directory is unavailable; no file will be changed", exc_info=True)
        logger, backup = None, _UnavailableBackup()

    fixed_issues = []
    fix_errors = []

    encoding_check = state.get("encoding_check", True)
    remaining_bom = list(state.get("encoding_bom_files") or [])
    remaining_disruptive = list(state.get("encoding_disruptive_files") or [])
    remaining_non_utf8 = list(state.get("encoding_non_utf8_files") or [])
    encoding_check_error = state.get("encoding_check_error")
    encoding_manual_only = state.get("encoding_manual_only", False)

    if not state.get("unicode_check") and sys.platform == "win32":
        console = ensure_utf8_console()
        if console.supported:
            fixed_issues.append("[FIXED] Unicode UTF-8 encoding reconfigured")
        else:
            fix_errors.append(f"Could not fix Unicode: {console.detail}")
        logger and logger.log_validation_result(
            "Level 0 (Pre-Flight Sanity Guard)", "Unicode UTF-8 Fix", console.supported
        )

    if not state.get("encoding_check"):
        try:
            project_root = Path(state.get("project_root", "."))
            bom_targets = state.get("encoding_bom_files")
            disruptive_targets = state.get("encoding_disruptive_files")
            non_utf8_targets = state.get("encoding_non_utf8_files")

            if bom_targets is None and disruptive_targets is None and non_utf8_targets is None:
                scan_res = scan_project_encodings(project_root)
                bom_targets = scan_res.bom_files
                disruptive_targets = scan_res.disruptive_files
                non_utf8_targets = scan_res.non_utf8_files

            bom_targets = list(bom_targets or [])
            disruptive_targets = list(disruptive_targets or [])
            non_utf8_targets = list(non_utf8_targets or [])

            fixed_bom_files = []
            fixed_disruptive_files = []

            for target in dict.fromkeys(bom_targets + disruptive_targets):
                py_file = _resolve_in_root(target, project_root, fix_errors)
                if py_file is None:
                    continue

                rel_path = _safe_rel_path(py_file, project_root)
                if is_advisory_file(rel_path):
                    continue
                original_bytes = None
                backed_up = False
                try:
                    original_bytes = py_file.read_bytes()
                    rewritten = safe_rewrite(original_bytes)
                    if rewritten is None:
                        continue

                    backed_up = backup.backup_file(
                        str(py_file),
                        "Level 0 (Pre-Flight Sanity Guard)",
                        "Before encoding fix",
                    )
                    if not backed_up:
                        _logger.error("Backup failed for %s, skipping encoding fix (fail-closed)", py_file)
                        fix_errors.append(f"Backup failed for {py_file.name}, auto-fix aborted")
                        continue

                    _atomic_write_bytes(py_file, rewritten)

                    post_scan = scan_file(py_file, project_root=project_root)
                    had_bom = original_bytes.startswith(UTF8_BOM)
                    respaced = rewritten != strip_boms(original_bytes)
                    failure = None
                    if (had_bom and post_scan.bom_files) or py_file.read_bytes() != rewritten:
                        failure = "BOM fix" if had_bom else "Encoding fix"
                    elif respaced:
                        try:
                            compile(rewritten.decode("utf-8"), str(py_file), "exec")
                        except SyntaxError:
                            _logger.error("Rewritten file does not compile: %s", py_file, exc_info=True)
                            failure = "Syntax"
                    if failure:
                        if backup:
                            backup.restore_file(str(py_file), "Level 0 (Pre-Flight Sanity Guard)")
                        else:
                            _atomic_write_bytes(py_file, original_bytes)
                        fix_errors.append(f"{failure} validation failed for {py_file.name}, file restored")
                        logger and logger.log_error(
                            "Level 0 (Pre-Flight Sanity Guard)",
                            f"{failure} validation failed for {py_file.name}",
                            severity="ERROR",
                            recovery_action="File restored from backup",
                        )
                        continue

                    if had_bom:
                        fixed_bom_files.append(rel_path)
                    if respaced:
                        fixed_disruptive_files.append(rel_path)
                    logger and logger.log_validation_result(
                        "Level 0 (Pre-Flight Sanity Guard)",
                        f"Encoding fix: {py_file.name}",
                        True,
                    )
                    if backup:
                        diff_path = backup.generate_diff(
                            str(py_file),
                            "Level 0 (Pre-Flight Sanity Guard)",
                            "encoding_fix",
                        )
                        logger and logger.log_decision(
                            "Level 0 (Pre-Flight Sanity Guard)",
                            "Safe encoding rewrite applied and validated",
                            f"Encoding rewrite applied to {py_file.name}",
                            chosen_option=f"Diff saved: {diff_path}",
                        )
                except Exception as exc:
                    if backed_up:
                        backup.restore_file(str(py_file), "Level 0 (Pre-Flight Sanity Guard)")
                    elif original_bytes is not None and py_file.read_bytes() != original_bytes:
                        try:
                            _atomic_write_bytes(py_file, original_bytes)
                        except Exception:
                            _logger.error("Could not restore %s", py_file, exc_info=True)
                    fix_errors.append(f"Could not fix encoding for {py_file.name}: {exc}")
                    logger and logger.log_error(
                        "Level 0 (Pre-Flight Sanity Guard)",
                        str(exc),
                        severity="ERROR",
                        recovery_action=f"File restored: {py_file.name}",
                    )

            if fixed_bom_files:
                fixed_issues.append(
                    f"[FIXED] Stripped UTF-8 BOM in {len(fixed_bom_files)} file(s): {', '.join(fixed_bom_files[:3])}"
                )
            if fixed_disruptive_files:
                fixed_issues.append(
                    f"[FIXED] Replaced non-breaking spaces in {len(fixed_disruptive_files)} file(s): {', '.join(fixed_disruptive_files[:3])}"
                )

            for non_utf8_str in non_utf8_targets:
                rel_path = _safe_rel_path(project_root / non_utf8_str, project_root)
                py_file = _resolve_in_root(non_utf8_str, project_root, fix_errors)
                diagnostic_desc = "Corrupt non-UTF-8 sequence or null byte"
                if py_file is not None:
                    try:
                        diag_scan = scan_file(py_file, project_root=project_root)
                        for v in diag_scan.violations:
                            if v.violation_type in ("NULL_BYTE", "CORRUPT_UTF8"):
                                ln = v.line_number or 1
                                col = v.column if v.column is not None else 0
                                diagnostic_desc = f"{v.description} at line {ln}, column {col}"
                                break
                    except Exception:
                        pass
                fix_errors.append(f"Non-UTF-8 corrupt file requires MANUAL review: {rel_path} ({diagnostic_desc})")
                logger and logger.log_error(
                    "Level 0 (Pre-Flight Sanity Guard)",
                    f"Corrupt/non-UTF-8 file cannot be auto-fixed: {rel_path} ({diagnostic_desc})",
                    severity="CRITICAL",
                    error_type="EncodingCorruptionError",
                    recovery_action="Requires manual developer review and remediation",
                )

            result = scan_project_encodings(project_root)
            encoding_check = result.encoding_check
            encoding_check_error = result.encoding_check_error
            encoding_manual_only = result.manual_only
            remaining_bom = result.bom_files
            remaining_non_utf8 = result.non_utf8_files
            remaining_disruptive = result.disruptive_files
            for left in remaining_disruptive:
                if left not in remaining_non_utf8:
                    fix_errors.append(f"Disruptive character requires MANUAL review: {left}")
            for left in remaining_bom:
                if left not in remaining_non_utf8 + remaining_disruptive:
                    fix_errors.append(f"BOM requires MANUAL review: {left}")
            if result.encoding_check is False and not (remaining_bom or remaining_disruptive or remaining_non_utf8):
                fix_errors.append(result.encoding_check_error)

        except Exception as e:
            fix_errors.append(f"Could not check encoding: {e}")
            logger and logger.log_error(
                "Level 0 (Pre-Flight Sanity Guard)",
                str(e),
                severity="ERROR",
                error_type="EncodingFixError",
            )

    if not state.get("windows_path_check"):
        try:
            from sdlc_engine.security.path_scan import rewrite_source
            from sdlc_engine.security.preflight_nodes import _iter_project_py_files
            from sdlc_engine.security.scan_utils import PATH_SCAN_CAP

            project_root = Path(state.get("project_root", "."))
            fixed_files = []
            manual = []

            violating_files = state.get("windows_path_violating_files")
            if violating_files is not None and isinstance(violating_files, list):
                candidates = violating_files
            else:
                candidates = [str(p.absolute()) for p in _iter_project_py_files(project_root, cap=PATH_SCAN_CAP)]
            resolved = (_resolve_in_root(f, project_root, fix_errors) for f in candidates)
            for py_file in [p for p in resolved if p is not None]:
                rel = _safe_rel_path(py_file, project_root)
                if is_advisory_file(rel):
                    continue
                original = None
                backed_up = False
                try:
                    original = py_file.read_bytes()
                    bom = codecs.BOM_UTF8 if original.startswith(codecs.BOM_UTF8) else b""
                    try:
                        content = original[len(bom) :].decode("utf-8")
                    except UnicodeDecodeError:
                        manual.append(f"{rel}: not valid UTF-8")
                        continue

                    updated, fixed, left = rewrite_source(content)
                    manual.extend(f"{rel}:{f.line} {f.reason}" for f in left)
                    if not fixed:
                        continue

                    backed_up = backup.backup_file(str(py_file), "Level 0 (Pre-Flight Sanity Guard)", "Before path fix")
                    if not backed_up:
                        _logger.error("Backup failed for %s, skipping modification (fail-closed)", py_file)
                        fix_errors.append(f"Backup failed for {py_file.name}, auto-fix aborted")
                        continue

                    try:
                        compile(updated, str(py_file), "exec")
                    except SyntaxError as syntax_error:
                        _logger.error("Syntax error detected in %s: %s", py_file, syntax_error)
                        fix_errors.append(f"Validation failed for {py_file.name}, file restored")
                        continue

                    _atomic_write_bytes(py_file, bom + updated.encode("utf-8"))

                    if backup and not backup.validate_file_integrity(str(py_file), "Level 0 (Pre-Flight Sanity Guard)"):
                        backup.restore_file(str(py_file), "Level 0 (Pre-Flight Sanity Guard)")
                        fix_errors.append(f"Validation failed for {py_file.name}, file restored")
                        continue

                    fixed_files.append(rel)
                    logger and logger.log_validation_result(
                        "Level 0 (Pre-Flight Sanity Guard)", f"Path fix: {py_file.name}", True
                    )
                    if backup:
                        diff_path = backup.generate_diff(str(py_file), "Level 0 (Pre-Flight Sanity Guard)", "path_fix")
                        logger and logger.log_decision(
                            "Level 0 (Pre-Flight Sanity Guard)",
                            "File modified and validated",
                            f"Path fix applied to {py_file.name}",
                            chosen_option=f"Diff saved: {diff_path}",
                        )
                except Exception as e:
                    if original is not None and py_file.read_bytes() != original:
                        try:
                            _atomic_write_bytes(py_file, original)
                        except OSError as restore_error:
                            _logger.error("Could not restore %s: %s", py_file, restore_error)
                    fix_errors.append(f"Could not fix {py_file.name}: {e}")
                    logger and logger.log_error(
                        "Level 0 (Pre-Flight Sanity Guard)",
                        str(e),
                        severity="ERROR",
                        recovery_action=f"File restored: {py_file.name}",
                    )

            if fixed_files:
                fixed_issues.append(
                    f"[FIXED] Fixed backslash paths in {len(fixed_files)} files: {', '.join(fixed_files[:3])}"
                )

            if manual:
                fix_errors.append(f"Paths needing a manual fix: {'; '.join(manual[:5])}")
            elif not fixed_files and not fix_errors:
                if len(list(_iter_project_py_files(project_root, cap=PATH_SCAN_CAP + 1))) > PATH_SCAN_CAP:
                    fix_errors.append(f"Scan truncated at {PATH_SCAN_CAP} Python files; the rest are unchecked")
                else:
                    fixed_issues.append("[FIXED] All paths already use forward slashes")

        except Exception as e:
            error_msg = f"Could not fix paths: {e}"
            fix_errors.append(error_msg)
            logger and logger.log_error(
                "Level 0 (Pre-Flight Sanity Guard)", str(e), severity="ERROR", error_type="PathFixError"
            )

    nothing_changed = not any(issue.startswith("[FIXED]") and " file" in issue for issue in fixed_issues)
    response = {
        "preflight_fixes_applied": fixed_issues,
        "preflight_fix_errors": fix_errors,
        "preflight_no_progress": nothing_changed,
        "preflight_ready_to_retry": True,
        "auto_fix_complete": not fix_errors and encoding_check,
        "auto_fix_applied": list(state.get("auto_fix_applied", [])) + fixed_issues,
    }
    if not state.get("encoding_check"):
        response.update(
            {
                "encoding_check": encoding_check,
                "encoding_bom_files": remaining_bom,
                "encoding_disruptive_files": remaining_disruptive,
                "encoding_non_utf8_files": remaining_non_utf8,
                "encoding_nonascii_files": remaining_non_utf8 + remaining_disruptive,
                "encoding_check_error": encoding_check_error,
                "encoding_manual_only": encoding_manual_only or (nothing_changed and not encoding_check),
            }
        )
    if not state.get("windows_path_check") and nothing_changed:
        response["windows_path_manual_only"] = True
    for line in fixed_issues + fix_errors:
        print(f"[LEVEL 0] {line}", file=sys.stderr)
    return response
