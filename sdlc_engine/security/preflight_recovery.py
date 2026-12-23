"""Level 0 (Pre-Flight Sanity Guard) Auto-Fix recovery and interactive fix functions.

Extracted from subgraphs/preflight_guard.py for modularity.
Windows-safe: ASCII only, no Unicode characters.

Contains:
- _load_failure_kb: Load Failure Prevention KB from policy file
- ask_preflight_guard_fix: Interactive user prompt for fix decisions
- fix_preflight_guard_issues: Auto-fix Level 0 (Pre-Flight Sanity Guard) issues with backup & validation
"""

import ast
import io
import logging
import os
import sys
import threading
import tokenize
import uuid
from pathlib import Path
from typing import Any, List, Optional, Tuple

from sdlc_engine.console_bootstrap import ensure_utf8_console
from sdlc_engine.routing.flow_state import FlowState
from sdlc_engine.security.encoding_scan import (
    _PROTECTED_TOKEN_NAMES,
    DISRUPTIVE_CONFUSABLES,
    UTF8_BOM,
    scan_file,
    scan_project_encodings,
)
from sdlc_engine.security.scan_utils import is_within
from sdlc_engine.session.backup_manager import BackupManager
from sdlc_engine.shared.logging.error_logger import ErrorLogger

from .preflight_merge import MAX_PREFLIGHT_ATTEMPTS

_logger = logging.getLogger(__name__)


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
        os.replace(tmp_file, file_path)
    except Exception:
        if tmp_file.exists():
            try:
                tmp_file.unlink()
            except OSError:
                pass
        raise


def _get_protected_spans(source: str) -> List[Tuple[int, int, int, int]]:
    """Extract line and column coordinate spans of protected strings, comments, and docstrings.

    Inspects Python lexical tokens to identify tokens that represent protected
    payloads immune to code syntax normalization, including strings, comments,
    and docstrings. Falls back to AST parsing if lexical tokenization fails.

    Args:
        source: Decoded Python source code string.

    Returns:
        List[Tuple[int, int, int, int]]: List of (start_line, start_col,
            end_line, end_col) bounding coordinates for protected token spans.
    """
    spans: List[Tuple[int, int, int, int]] = []
    stream = io.BytesIO(source.encode("utf-8"))
    try:
        for tok in tokenize.tokenize(stream.readline):
            tok_name = tokenize.tok_name.get(tok.type, "")
            if tok_name in _PROTECTED_TOKEN_NAMES:
                spans.append((tok.start[0], tok.start[1], tok.end[0], tok.end[1]))
        if spans:
            return spans
    except Exception:
        pass

    try:
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                sl = getattr(node, "lineno", None)
                sc = getattr(node, "col_offset", None)
                el = getattr(node, "end_lineno", None)
                ec = getattr(node, "end_col_offset", None)
                if sl is not None and sc is not None and el is not None and ec is not None:
                    spans.append((sl, sc, el, ec))
    except Exception:
        pass

    return spans


def _is_in_protected_span(
    line_idx: int,
    col_idx: int,
    spans: List[Tuple[int, int, int, int]],
) -> bool:
    """Check whether a specific line and column coordinate falls within any protected span.

    Args:
        line_idx: 1-indexed source line coordinate.
        col_idx: 0-indexed column character offset.
        spans: Bounding coordinate tuples (start_line, start_col, end_line, end_col).

    Returns:
        bool: True if coordinate is inside any protected span, False otherwise.
    """
    for sl, sc, el, ec in spans:
        if sl == el == line_idx:
            if sc <= col_idx < ec:
                return True
        elif sl <= line_idx <= el:
            if line_idx == sl and col_idx >= sc:
                return True
            elif line_idx == el and col_idx < ec:
                return True
            elif sl < line_idx < el:
                return True
    return False


def _normalize_disruptive_syntax(source: str) -> str:
    """Normalize disruptive confusable characters located in executable syntax tokens.

    Preserves 100% byte-for-byte immunity for characters within string literals,
    docstrings, and comments while replacing disruptive typographical characters
    such as smart quotes, non-breaking spaces, and zero-width spaces in syntax
    positions with canonical ASCII equivalents.

    Args:
        source: Decoded Python source code string.

    Returns:
        str: Cleaned Python source string with normalized syntax tokens.
    """
    spans = _get_protected_spans(source)
    lines = source.splitlines(keepends=True)
    out_lines: List[str] = []

    if spans:
        for line_idx, line in enumerate(lines, start=1):
            new_chars: List[str] = []
            for col_idx, char in enumerate(line):
                if _is_in_protected_span(line_idx, col_idx, spans):
                    new_chars.append(char)
                else:
                    if char in DISRUPTIVE_CONFUSABLES:
                        new_chars.append(DISRUPTIVE_CONFUSABLES[char])
                    else:
                        new_chars.append(char)
            out_lines.append("".join(new_chars))
        return "".join(out_lines)

    in_triple_double = False
    in_triple_single = False
    in_single_double = False
    in_single_single = False

    for line_idx, line in enumerate(lines, start=1):
        idx = 0
        line_len = len(line)
        new_chars = []
        while idx < line_len:
            char = line[idx]

            if in_triple_double:
                new_chars.append(char)
                if line[idx : idx + 3] == '"""':
                    k = idx - 1
                    num_bs = 0
                    while k >= 0 and line[k] == "\\":
                        num_bs += 1
                        k -= 1
                    if num_bs % 2 == 0:
                        in_triple_double = False
                        new_chars.extend(line[idx + 1 : idx + 3])
                        idx += 3
                        continue
                idx += 1
                continue

            if in_triple_single:
                new_chars.append(char)
                if line[idx : idx + 3] == "'''":
                    k = idx - 1
                    num_bs = 0
                    while k >= 0 and line[k] == "\\":
                        num_bs += 1
                        k -= 1
                    if num_bs % 2 == 0:
                        in_triple_single = False
                        new_chars.extend(line[idx + 1 : idx + 3])
                        idx += 3
                        continue
                idx += 1
                continue

            if in_single_double:
                new_chars.append(char)
                if char == '"':
                    k = idx - 1
                    num_bs = 0
                    while k >= 0 and line[k] == "\\":
                        num_bs += 1
                        k -= 1
                    if num_bs % 2 == 0:
                        in_single_double = False
                idx += 1
                continue

            if in_single_single:
                new_chars.append(char)
                if char == "'":
                    k = idx - 1
                    num_bs = 0
                    while k >= 0 and line[k] == "\\":
                        num_bs += 1
                        k -= 1
                    if num_bs % 2 == 0:
                        in_single_single = False
                idx += 1
                continue

            if char == "#":
                new_chars.append(line[idx:])
                break

            if line[idx : idx + 3] == '"""':
                in_triple_double = True
                new_chars.extend(line[idx : idx + 3])
                idx += 3
                continue

            if line[idx : idx + 3] == "'''":
                in_triple_single = True
                new_chars.extend(line[idx : idx + 3])
                idx += 3
                continue

            if char == '"':
                in_single_double = True
                new_chars.append(char)
                idx += 1
                continue

            if char == "'":
                in_single_single = True
                new_chars.append(char)
                idx += 1
                continue

            if char in DISRUPTIVE_CONFUSABLES:
                new_chars.append(DISRUPTIVE_CONFUSABLES[char])
            else:
                new_chars.append(char)
            idx += 1

        out_lines.append("".join(new_chars))

    return "".join(out_lines)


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

    IMPORTANT: After 3 attempts, automatically continues to Level 1 with warnings,
    regardless of check status. This prevents infinite retry loops.

    IMPORTANT: When running in hook context (no stdin), automatically defaults
    to "auto-fix" for a seamless experience without hanging.

    Args:
        state: FlowState with failed checks

    Returns:
        Updated state with user choice and attempt tracking
    """
    attempt = state.get("preflight_retry_count", 0) + 1

    if attempt > MAX_PREFLIGHT_ATTEMPTS:
        session_id = state.get("session_id")
        log_base_dir = state.get("log_base_dir") or state.get("backup_base_dir")
        logger = ErrorLogger(session_id, log_base_dir=log_base_dir) if session_id else None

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

        encoding_lines = [f"  [FAIL] Strict UTF-8 & Token Cleanliness: {encoding_msg}"]
        if bom_files:
            sample = ", ".join(bom_files[:3])
            suffix = f" ... and {len(bom_files) - 3} more" if len(bom_files) > 3 else ""
            encoding_lines.append(
                f"         * UTF-8 BOM headers ({len(bom_files)} files, auto-fixable): {sample}{suffix}"
            )
        if disruptive_files:
            sample = ", ".join(disruptive_files[:3])
            suffix = f" ... and {len(disruptive_files) - 3} more" if len(disruptive_files) > 3 else ""
            encoding_lines.append(
                f"         * Disruptive syntax tokens ({len(disruptive_files)} files, auto-fixable): {sample}{suffix}"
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

    user_choice = "auto-fix"
    if sys.stdin.isatty() and sys.stdout.isatty():
        sys.stdout.write(message + "\n")
        try:
            user_choice = input("\nYour choice [auto-fix/skip]: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            _logger.info("Terminal input interrupted, falling back to auto-fix")
            user_choice = "auto-fix"
        except Exception as e:
            _logger.warning("Could not read input from terminal (%s), falling back to auto-fix", e)
            user_choice = "auto-fix"
    else:
        _logger.info(
            "[LEVEL 0 (PRE-FLIGHT SANITY GUARD)] Running in non-interactive / hook context; auto-defaulting to auto-fix"
        )
        user_choice = "auto-fix"

    if user_choice not in ["auto-fix", "skip"]:
        user_choice = "auto-fix"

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
    2. Strict UTF-8 integrity and token cleanliness per Policy #2 (v2.1.0):
       - Lossless UTF-8 BOM header stripping with byte-level verification.
       - Token-constrained disruptive confusable normalization (smart quotes, NBSP,
         zero-width spaces) restricted exclusively to executable code syntax tokens
         while preserving string literals, docstrings, and comments byte-identical.
       - Fail-closed backup creation prior to mutation and immediate atomic rollback
         if AST compilation or post-fix verification scanning detects residual defects.
       - Non-auto-fixable binary corruptions and null bytes flagged for manual developer review.
    3. Windows backslash drive paths converted to canonical forward slashes.

    Args:
        state: FlowState containing preflight verification results and project context.

    Returns:
        dict: Updated FlowState mapping with applied remediation details, error logs,
            retry status, and synchronized encoding integrity state keys.
    """

    session_id = state.get("session_id")
    backup_base_dir = state.get("backup_base_dir")
    log_base_dir = state.get("log_base_dir") or backup_base_dir
    logger = ErrorLogger(session_id, log_base_dir=log_base_dir) if session_id else None
    backup = BackupManager(session_id, backup_base_dir=backup_base_dir) if session_id else None

    fixed_issues = []
    fix_errors = []

    encoding_check = state.get("encoding_check", True)
    remaining_bom = list(state.get("encoding_bom_files") or [])
    remaining_disruptive = list(state.get("encoding_disruptive_files") or [])
    remaining_non_utf8 = list(state.get("encoding_non_utf8_files") or [])
    encoding_check_error = state.get("encoding_check_error")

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

            for bom_file_str in bom_targets:
                py_file = _resolve_in_root(bom_file_str, project_root, fix_errors)
                if py_file is None:
                    continue

                rel_path = _safe_rel_path(py_file, project_root)
                original_bytes = None
                try:
                    original_bytes = py_file.read_bytes()
                    if not original_bytes.startswith(UTF8_BOM):
                        fixed_bom_files.append(rel_path)
                        continue

                    if backup:
                        backup_ok = backup.backup_file(
                            str(py_file),
                            "Level 0 (Pre-Flight Sanity Guard)",
                            "Before encoding BOM fix",
                        )
                        if not backup_ok:
                            _logger.error(
                                "Backup failed for %s, skipping BOM fix (fail-closed)",
                                py_file,
                            )
                            fix_errors.append(f"Backup failed for {py_file.name}, auto-fix aborted")
                            continue

                    stripped_bytes = original_bytes[len(UTF8_BOM) :]
                    _atomic_write_bytes(py_file, stripped_bytes)

                    post_scan = scan_file(py_file, project_root=project_root)
                    if not post_scan.bom_files:
                        fixed_bom_files.append(rel_path)
                        logger and logger.log_validation_result(
                            "Level 0 (Pre-Flight Sanity Guard)",
                            f"BOM fix: {py_file.name}",
                            True,
                        )
                        if backup:
                            diff_path = backup.generate_diff(
                                str(py_file),
                                "Level 0 (Pre-Flight Sanity Guard)",
                                "bom_fix",
                            )
                            logger and logger.log_decision(
                                "Level 0 (Pre-Flight Sanity Guard)",
                                "BOM header stripped and validated",
                                f"Lossless BOM removal applied to {py_file.name}",
                                chosen_option=f"Diff saved: {diff_path}",
                            )
                    else:
                        if backup:
                            backup.restore_file(str(py_file), "Level 0 (Pre-Flight Sanity Guard)")
                        else:
                            _atomic_write_bytes(py_file, original_bytes)
                        fix_errors.append(f"BOM fix validation failed for {py_file.name}, file restored")
                        logger and logger.log_error(
                            "Level 0 (Pre-Flight Sanity Guard)",
                            f"BOM validation failed for {py_file.name}",
                            severity="ERROR",
                            recovery_action="File restored from backup",
                        )
                except Exception as exc:
                    if backup:
                        backup.restore_file(str(py_file), "Level 0 (Pre-Flight Sanity Guard)")
                    elif original_bytes is not None:
                        try:
                            _atomic_write_bytes(py_file, original_bytes)
                        except Exception:
                            pass
                    fix_errors.append(f"Could not fix BOM for {py_file.name}: {exc}")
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

            for dis_file_str in disruptive_targets:
                py_file = _resolve_in_root(dis_file_str, project_root, fix_errors)
                if py_file is None:
                    continue

                rel_path = _safe_rel_path(py_file, project_root)
                original_bytes = None
                try:
                    original_bytes = py_file.read_bytes()
                    try:
                        content = original_bytes.decode("utf-8")
                    except UnicodeDecodeError:
                        continue

                    normalized = _normalize_disruptive_syntax(content)
                    if normalized == content:
                        fixed_disruptive_files.append(rel_path)
                        continue

                    if backup:
                        backup_ok = backup.backup_file(
                            str(py_file),
                            "Level 0 (Pre-Flight Sanity Guard)",
                            "Before disruptive syntax fix",
                        )
                        if not backup_ok:
                            _logger.error(
                                "Backup failed for %s, skipping disruptive fix (fail-closed)",
                                py_file,
                            )
                            fix_errors.append(f"Backup failed for {py_file.name}, auto-fix aborted")
                            continue

                    _atomic_write_text(py_file, normalized, encoding="utf-8")

                    is_valid = False
                    try:
                        compile(normalized, str(py_file), "exec")
                        is_valid = True
                    except SyntaxError as se:
                        _logger.error("Syntax compilation error detected in %s: %s", py_file, se)

                    post_scan = scan_file(py_file, project_root=project_root)
                    if is_valid and not post_scan.disruptive_files:
                        fixed_disruptive_files.append(rel_path)
                        logger and logger.log_validation_result(
                            "Level 0 (Pre-Flight Sanity Guard)",
                            f"Syntax fix: {py_file.name}",
                            True,
                        )
                        if backup:
                            diff_path = backup.generate_diff(
                                str(py_file),
                                "Level 0 (Pre-Flight Sanity Guard)",
                                "syntax_fix",
                            )
                            logger and logger.log_decision(
                                "Level 0 (Pre-Flight Sanity Guard)",
                                "Disruptive syntax normalized and validated",
                                f"Syntax normalization applied to {py_file.name}",
                                chosen_option=f"Diff saved: {diff_path}",
                            )
                    else:
                        if backup:
                            backup.restore_file(str(py_file), "Level 0 (Pre-Flight Sanity Guard)")
                        else:
                            _atomic_write_bytes(py_file, original_bytes)
                        fix_errors.append(f"Syntax validation failed for {py_file.name}, file restored")
                        logger and logger.log_error(
                            "Level 0 (Pre-Flight Sanity Guard)",
                            f"Syntax validation failed for {py_file.name}",
                            severity="ERROR",
                            recovery_action="File restored from backup",
                        )
                except Exception as exc:
                    if backup:
                        backup.restore_file(str(py_file), "Level 0 (Pre-Flight Sanity Guard)")
                    elif original_bytes is not None:
                        try:
                            _atomic_write_bytes(py_file, original_bytes)
                        except Exception:
                            pass
                    fix_errors.append(f"Could not fix syntax for {py_file.name}: {exc}")
                    logger and logger.log_error(
                        "Level 0 (Pre-Flight Sanity Guard)",
                        str(exc),
                        severity="ERROR",
                        recovery_action=f"File restored: {py_file.name}",
                    )

            if fixed_disruptive_files:
                fixed_issues.append(
                    f"[FIXED] Normalized disruptive syntax in {len(fixed_disruptive_files)} file(s): {', '.join(fixed_disruptive_files[:3])}"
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

            remaining_bom = [
                f
                for f in bom_targets
                if _safe_rel_path(Path(f) if Path(f).is_absolute() else (project_root / f), project_root)
                not in fixed_bom_files
            ]
            remaining_disruptive = [
                f
                for f in disruptive_targets
                if _safe_rel_path(Path(f) if Path(f).is_absolute() else (project_root / f), project_root)
                not in fixed_disruptive_files
            ]
            remaining_non_utf8 = list(non_utf8_targets)

            encoding_check = len(remaining_bom) == 0 and len(remaining_disruptive) == 0 and len(remaining_non_utf8) == 0

            error_parts = []
            if remaining_bom:
                sample = ", ".join(remaining_bom[:3])
                suffix = f" ... and {len(remaining_bom) - 3} more" if len(remaining_bom) > 3 else ""
                error_parts.append(f"UTF-8 BOM detected in {len(remaining_bom)} file(s): {sample}{suffix}")
            if remaining_non_utf8:
                sample = ", ".join(remaining_non_utf8[:3])
                suffix = f" ... and {len(remaining_non_utf8) - 3} more" if len(remaining_non_utf8) > 3 else ""
                error_parts.append(
                    f"Corrupt/non-UTF-8/null bytes in {len(remaining_non_utf8)} file(s): {sample}{suffix}"
                )
            if remaining_disruptive:
                sample = ", ".join(remaining_disruptive[:3])
                suffix = f" ... and {len(remaining_disruptive) - 3} more" if len(remaining_disruptive) > 3 else ""
                error_parts.append(
                    f"Disruptive syntax characters in {len(remaining_disruptive)} file(s): {sample}{suffix}"
                )

            encoding_check_error = "; ".join(error_parts) if error_parts else None

        except Exception as e:
            fix_errors.append(f"Could not check encoding: {e}")
            logger and logger.log_error(
                "Level 0 (Pre-Flight Sanity Guard)",
                str(e),
                severity="ERROR",
                error_type="EncodingFixError",
            )

    if not state.get("windows_path_check") and sys.platform == "win32":
        try:
            import re as _re_fix

            from sdlc_engine.security.path_scan import DRIVE_PATH_RE as _DRIVE_PATH_RE
            from sdlc_engine.security.path_scan import get_docstring_spans as _get_docstring_spans
            from sdlc_engine.security.path_scan import has_drive_path as _has_drive_path
            from sdlc_engine.security.path_scan import is_drive_path_match as _is_drive_path_match
            from sdlc_engine.security.preflight_nodes import _iter_project_py_files

            project_root = Path(state.get("project_root", "."))
            fixed_files = []
            issues = []

            violating_files = state.get("windows_path_violating_files")
            if violating_files is not None and isinstance(violating_files, list):
                candidates = violating_files
            else:
                candidates = [str(p.absolute()) for p in _iter_project_py_files(project_root, cap=500)]
            resolved = (_resolve_in_root(f, project_root, fix_errors) for f in candidates)
            _fix_files = [p for p in resolved if p is not None]
            for py_file in _fix_files:
                try:
                    try:
                        content = py_file.read_text(encoding="utf-8-sig")
                    except UnicodeDecodeError:
                        _logger.warning("Non-UTF-8 file skipped from auto-fix: %s", py_file)
                        continue

                    if not _has_drive_path(content):
                        continue
                    if "\\" in content and ":\\" in content:
                        original_content = content

                        if backup:
                            backup_ok = backup.backup_file(
                                str(py_file), "Level 0 (Pre-Flight Sanity Guard)", "Before path fix"
                            )
                            if not backup_ok:
                                _logger.error("Backup failed for %s, skipping modification (fail-closed)", py_file)
                                fix_errors.append(f"Backup failed for {py_file.name}, auto-fix aborted")
                                continue

                        docstring_spans = _get_docstring_spans(content)

                        def _fix_drive_path(m: Any) -> str:
                            """Normalize matched Windows drive paths to forward-slash representation.

                            Preserves matches located within docstrings or that fail
                            drive path syntax validation.

                            Args:
                                m: Regex match object.

                            Returns:
                                Normalized forward-slash path string.
                            """
                            if docstring_spans and any(s <= m.start() < e for s, e in docstring_spans):
                                return m.group(0)
                            if not _is_drive_path_match(m):
                                return m.group(0)
                            drive = m.group(1)
                            rest = m.group(3).lstrip("\\/")
                            cleaned_rest = _re_fix.sub(r"\\+", "/", rest)
                            return f"{drive}:/{cleaned_rest}"

                        content = _DRIVE_PATH_RE.sub(_fix_drive_path, content)

                        if content != original_content:
                            _atomic_write_text(py_file, content, encoding="utf-8")

                            if backup:
                                if backup.validate_file_integrity(str(py_file), "Level 0 (Pre-Flight Sanity Guard)"):
                                    fixed_files.append(_safe_rel_path(py_file, project_root))
                                    logger and logger.log_validation_result(
                                        "Level 0 (Pre-Flight Sanity Guard)", f"Path fix: {py_file.name}", True
                                    )

                                    diff_path = backup.generate_diff(
                                        str(py_file), "Level 0 (Pre-Flight Sanity Guard)", "path_fix"
                                    )
                                    logger and logger.log_decision(
                                        "Level 0 (Pre-Flight Sanity Guard)",
                                        "File modified and validated",
                                        f"Path fix applied to {py_file.name}",
                                        chosen_option=f"Diff saved: {diff_path}",
                                    )
                                else:
                                    backup.restore_file(str(py_file), "Level 0 (Pre-Flight Sanity Guard)")
                                    fix_errors.append(f"Validation failed for {py_file.name}, file restored")
                                    logger and logger.log_error(
                                        "Level 0 (Pre-Flight Sanity Guard)",
                                        f"Validation failed for {py_file.name}",
                                        severity="ERROR",
                                        recovery_action="File restored from backup",
                                    )
                            else:
                                is_valid = False
                                try:
                                    compile(content, str(py_file), "exec")
                                    is_valid = True
                                except SyntaxError as se:
                                    _logger.error("Syntax error detected in %s: %s", py_file, se)

                                if is_valid:
                                    fixed_files.append(_safe_rel_path(py_file, project_root))
                                    logger and logger.log_validation_result(
                                        "Level 0 (Pre-Flight Sanity Guard)", f"Path fix: {py_file.name}", True
                                    )
                                else:
                                    _atomic_write_text(py_file, original_content, encoding="utf-8")
                                    fix_errors.append(f"Validation failed for {py_file.name}, file restored")
                                    logger and logger.log_error(
                                        "Level 0 (Pre-Flight Sanity Guard)",
                                        f"Validation failed for {py_file.name}",
                                        severity="ERROR",
                                        recovery_action="File restored from original content",
                                    )
                        else:
                            issues.append(_safe_rel_path(py_file, project_root))
                except Exception as e:
                    if backup:
                        backup.restore_file(str(py_file), "Level 0 (Pre-Flight Sanity Guard)")
                    elif "original_content" in locals():
                        try:
                            _atomic_write_text(py_file, original_content, encoding="utf-8")
                        except Exception:
                            pass
                    error_msg = f"Could not fix {py_file.name}: {e}"
                    fix_errors.append(error_msg)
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

            if issues:
                fix_errors.append(f"Files with escape sequences only (not path separators): {', '.join(issues[:2])}")

            if not fixed_files and not issues:
                fixed_issues.append("[FIXED] All paths already use forward slashes")

        except Exception as e:
            error_msg = f"Could not fix paths: {e}"
            fix_errors.append(error_msg)
            logger and logger.log_error(
                "Level 0 (Pre-Flight Sanity Guard)", str(e), severity="ERROR", error_type="PathFixError"
            )

    response = {
        "preflight_fixes_applied": fixed_issues,
        "preflight_fix_errors": fix_errors,
        "preflight_ready_to_retry": True,
        "auto_fix_complete": len(fix_errors) == 0,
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
            }
        )
    return response
