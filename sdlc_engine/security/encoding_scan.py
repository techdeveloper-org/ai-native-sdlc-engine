"""Encoding validation and strict UTF-8 integrity scanning engine.

Implements the Level 0 Pre-Flight Guard encoding scanner per the Elevated
v2.1.0 Encoding Validation & Strict UTF-8 Integrity Policy. Replaces legacy
ASCII-only constraints with strict UTF-8 validation while providing absolute
immunity for internationalized text, non-Latin scripts, and symbols within
string literals and docstrings.
"""

import ast
from dataclasses import dataclass, field
import io
import logging
import os
from pathlib import Path
import tokenize
from typing import Any, Dict, List, Optional, Set, Tuple

_logger = logging.getLogger(__name__)

# ============================================================================
# BYTE ORDER MARK (BOM) CONSTANTS
# ============================================================================

UTF8_BOM: bytes = b"\xef\xbb\xbf"
UTF16_LE_BOM: bytes = b"\xff\xfe"
UTF16_BE_BOM: bytes = b"\xfe\xff"
UTF32_LE_BOM: bytes = b"\xff\xfe\x00\x00"
UTF32_BE_BOM: bytes = b"\x00\x00\xfe\xff"

# ============================================================================
# DISRUPTIVE CONFUSABLES & NORMALIZATION MAPPING
# ============================================================================

DISRUPTIVE_CONFUSABLES: Dict[str, str] = {
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2013": "-",
    "\u2014": "-",
    "\u00a0": " ",
    "\u202f": " ",
    "\u200b": "",
    "\ufeff": "",
    "\u200c": "",
    "\u200d": "",
    "\u200e": "",
    "\u200f": "",
    "\u202a": "",
    "\u202b": "",
    "\u202c": "",
    "\u202d": "",
    "\u202e": "",
}

DISRUPTIVE_CHARS_SET: Set[str] = set(DISRUPTIVE_CONFUSABLES.keys())

_VENDOR_DIR_NAMES: Set[str] = {
    ".venv",
    "venv",
    "env",
    "node_modules",
    "site-packages",
    ".git",
    "__pycache__",
    "dist",
    "build",
    ".tox",
    ".mypy_cache",
    ".pytest_cache",
    ".eggs",
    "sessions",
    ".sdlc",
    ".claude",
    ".gemini",
    ".ruff_cache",
    ".hypothesis",
}

_PROTECTED_TOKEN_NAMES: Set[str] = {
    "STRING",
    "COMMENT",
    "ENCODING",
    "FSTRING_MIDDLE",
    "FSTRING_START",
    "FSTRING_END",
}


# ============================================================================
# DOMAIN EXCEPTIONS
# ============================================================================


class EncodingSecurityException(Exception):
    """Base exception for all encoding and token security violations."""

    def __init__(
        self,
        message: str,
        file_path: Optional[Path] = None,
        line_number: Optional[int] = None,
        column: Optional[int] = None,
    ) -> None:
        """Initialize base encoding exception with diagnostic coordinates.

        Args:
            message: Diagnostic violation explanation.
            file_path: Path of the file triggering the violation.
            line_number: Line number where defect was detected.
            column: Column offset where defect was detected.
        """
        super().__init__(message)
        self.file_path = file_path
        self.line_number = line_number
        self.column = column


class BOMDetectedViolation(EncodingSecurityException):
    """Raised when a Byte Order Mark header is detected in a source file."""


class CorruptUTF8ByteSequenceViolation(EncodingSecurityException):
    """Raised when invalid UTF-8 byte sequences or unescaped codepages are encountered."""


class NullByteBinaryCorruptionViolation(EncodingSecurityException):
    """Raised when binary null bytes are discovered in a source file."""


class DisruptiveCharacterViolation(EncodingSecurityException):
    """Raised when disruptive confusable characters are present in executable code tokens."""


# ============================================================================
# DATACLASSES
# ============================================================================


@dataclass
class EncodingViolation:
    """Represents a specific encoding defect or disruptive token in a file.

    Attributes:
        file_path: Path of the affected file.
        violation_type: Categorization code ('BOM', 'NULL_BYTE', 'CORRUPT_UTF8',
            'DISRUPTIVE_CHAR').
        line_number: 1-indexed line coordinate if identifiable.
        column: 0-indexed column coordinate if identifiable.
        character: Offending character literal if identifiable.
        codepoint: Unicode codepoint representation (e.g. 'U+201C').
        token_type: Lexical token type where the character occurred.
        description: Diagnostic human-readable summary of the defect.
    """

    file_path: Path
    violation_type: str
    line_number: Optional[int] = None
    column: Optional[int] = None
    character: Optional[str] = None
    codepoint: Optional[str] = None
    token_type: Optional[str] = None
    description: str = ""


@dataclass
class EncodingScanResult:
    """Aggregated results from scanning files or an entire project for encoding issues.

    Attributes:
        encoding_check: True if all scanned files are valid UTF-8, BOM-free,
            null-free, and free of disruptive code tokens; False otherwise.
        scanned_files_count: Total count of files inspected.
        violations: List of all detected EncodingViolation instances.
        bom_files: Relative paths of files containing UTF-8 BOM headers.
        non_utf8_files: Relative paths of files with corrupt bytes or null bytes.
        disruptive_files: Relative paths of files with disruptive syntax tokens.
        encoding_check_error: Concise error summary reporting up to first 3 files
            per category.
    """

    encoding_check: bool = True
    scanned_files_count: int = 0
    violations: List[EncodingViolation] = field(default_factory=list)
    bom_files: List[str] = field(default_factory=list)
    non_utf8_files: List[str] = field(default_factory=list)
    disruptive_files: List[str] = field(default_factory=list)
    encoding_check_error: Optional[str] = None

    @property
    def is_valid(self) -> bool:
        """Evaluate if the scan result is completely free of violations.

        Returns:
            bool: True if encoding_check passed without any violations.
        """
        return self.encoding_check

    def to_dict(self) -> Dict[str, Any]:
        """Convert scan result into a dictionary matching FlowState keys.

        Returns:
            Dict[str, Any]: Mapping of state keys to scan results.
        """
        return {
            "encoding_check": self.encoding_check,
            "encoding_bom_files": list(self.bom_files),
            "encoding_non_utf8_files": list(self.non_utf8_files),
            "encoding_disruptive_files": list(self.disruptive_files),
            "encoding_check_error": self.encoding_check_error,
        }


# ============================================================================
# CORE DETECTION FUNCTIONS
# ============================================================================


def is_utf8_bom(data: bytes) -> bool:
    """Check if binary sequence begins with a UTF-8 Byte Order Mark (BOM).

    Args:
        data: Raw binary file content.

    Returns:
        bool: True if data starts with b"\xef\xbb\xbf", False otherwise.
    """
    return data.startswith(UTF8_BOM)


def has_null_bytes(data: bytes) -> Tuple[bool, int]:
    """Scan raw bytes for the presence of binary null byte corruption.

    Args:
        data: Raw binary file content.

    Returns:
        Tuple[bool, int]: (True, offset) of the first null byte if detected,
            or (False, -1) if no null bytes exist.
    """
    offset = data.find(b"\x00")
    if offset != -1:
        return True, offset
    return False, -1


def validate_binary_utf8(data: bytes) -> Tuple[bool, Optional[str], Optional[int]]:
    """Validate whether binary data is strictly decodable as UTF-8.

    Args:
        data: Raw binary file content.

    Returns:
        Tuple[bool, Optional[str], Optional[int]]: (True, None, None) on clean
            decode, or (False, reason, byte_offset) if a decode error is raised.
    """
    try:
        data.decode("utf-8")
        return True, None, None
    except UnicodeDecodeError as exc:
        return False, str(exc), exc.start


def _scan_tokens_fallback(file_path: Path, source: str) -> List[EncodingViolation]:
    """Fallback lexical scanner for files failing standard tokenizer passes.

    Applies AST-based string span masking when syntax allows, or falls back to
    quote-state tracking to isolate and examine code syntax characters while
    preserving complete immunity for string literals and docstrings.

    Args:
        file_path: Path of the file being inspected.
        source: Decoded UTF-8 source text.

    Returns:
        List[EncodingViolation]: Detected disruptive token violations.
    """
    violations: List[EncodingViolation] = []
    lines = source.splitlines(keepends=True)

    try:
        tree = ast.parse(source)
        string_spans: List[Tuple[int, int, int, int]] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                sl = getattr(node, "lineno", None)
                sc = getattr(node, "col_offset", None)
                el = getattr(node, "end_lineno", None)
                ec = getattr(node, "end_col_offset", None)
                if sl is not None and sc is not None and el is not None and ec is not None:
                    string_spans.append((sl, sc, el, ec))

        for line_idx, line in enumerate(lines, start=1):
            comment_start = line.find("#")
            for col_idx, char in enumerate(line):
                if comment_start != -1 and col_idx >= comment_start:
                    break
                if char in DISRUPTIVE_CHARS_SET:
                    in_string = False
                    for sl, sc, el, ec in string_spans:
                        if sl == el == line_idx:
                            if sc <= col_idx < ec:
                                in_string = True
                                break
                        elif sl <= line_idx <= el:
                            if line_idx == sl and col_idx >= sc:
                                in_string = True
                                break
                            elif line_idx == el and col_idx < ec:
                                in_string = True
                                break
                            elif sl < line_idx < el:
                                in_string = True
                                break
                    if not in_string:
                        codepoint = f"U+{ord(char):04X}"
                        violations.append(
                            EncodingViolation(
                                file_path=file_path,
                                violation_type="DISRUPTIVE_CHAR",
                                line_number=line_idx,
                                column=col_idx,
                                character=char,
                                codepoint=codepoint,
                                token_type="FALLBACK_AST",
                                description=(
                                    f"Disruptive character '{char}' ({codepoint}) "
                                    f"detected in syntax at line {line_idx}, column {col_idx}"
                                ),
                            )
                        )
        return violations
    except (SyntaxError, ValueError):
        pass

    in_triple_double = False
    in_triple_single = False
    in_single_double = False
    in_single_single = False

    for line_idx, line in enumerate(lines, start=1):
        idx = 0
        line_len = len(line)
        while idx < line_len:
            char = line[idx]

            if in_triple_double:
                if line[idx : idx + 3] == '"""' and (idx == 0 or line[idx - 1] != "\\"):
                    in_triple_double = False
                    idx += 3
                    continue
                idx += 1
                continue

            if in_triple_single:
                if line[idx : idx + 3] == "'''" and (idx == 0 or line[idx - 1] != "\\"):
                    in_triple_single = False
                    idx += 3
                    continue
                idx += 1
                continue

            if in_single_double:
                if char == '"' and (idx == 0 or line[idx - 1] != "\\"):
                    in_single_double = False
                idx += 1
                continue

            if in_single_single:
                if char == "'" and (idx == 0 or line[idx - 1] != "\\"):
                    in_single_single = False
                idx += 1
                continue

            if char == "#":
                break

            if line[idx : idx + 3] == '"""':
                in_triple_double = True
                idx += 3
                continue

            if line[idx : idx + 3] == "'''":
                in_triple_single = True
                idx += 3
                continue

            if char == '"':
                in_single_double = True
                idx += 1
                continue

            if char == "'":
                in_single_single = True
                idx += 1
                continue

            if char in DISRUPTIVE_CHARS_SET:
                codepoint = f"U+{ord(char):04X}"
                violations.append(
                    EncodingViolation(
                        file_path=file_path,
                        violation_type="DISRUPTIVE_CHAR",
                        line_number=line_idx,
                        column=idx,
                        character=char,
                        codepoint=codepoint,
                        token_type="FALLBACK_LINE",
                        description=(
                            f"Disruptive character '{char}' ({codepoint}) "
                            f"detected in syntax at line {line_idx}, column {idx}"
                        ),
                    )
                )
            idx += 1

    return violations


def scan_file_tokens(file_path: Path, content_bytes: bytes) -> List[EncodingViolation]:
    """Scan decoded source tokens for disruptive confusable characters.

    Enforces the Critical Immunity Rule: all string literals, docstrings,
    and comment tokens are 100% protected and excluded from syntax cleanliness
    checks. Only executable code tokens (e.g. NAME, OP, NUMBER, INDENT) are
    checked for confusable disruptive codepoints.

    Args:
        file_path: Path to the target source file.
        content_bytes: Raw bytes of the UTF-8 source content.

    Returns:
        List[EncodingViolation]: Detected token-level violations.
    """
    violations: List[EncodingViolation] = []
    stream = io.BytesIO(content_bytes)

    try:
        for tok in tokenize.tokenize(stream.readline):
            tok_name = tokenize.tok_name.get(tok.type, "")
            if tok_name in _PROTECTED_TOKEN_NAMES:
                continue

            tok_text = tok.string
            for offset, char in enumerate(tok_text):
                if char in DISRUPTIVE_CHARS_SET:
                    codepoint = f"U+{ord(char):04X}"
                    violations.append(
                        EncodingViolation(
                            file_path=file_path,
                            violation_type="DISRUPTIVE_CHAR",
                            line_number=tok.start[0],
                            column=tok.start[1] + offset,
                            character=char,
                            codepoint=codepoint,
                            token_type=tok_name,
                            description=(
                                f"Disruptive character '{char}' ({codepoint}) "
                                f"detected in {tok_name} token '{tok_text}'"
                            ),
                        )
                    )
    except (tokenize.TokenError, IndentationError, SyntaxError):
        try:
            source = content_bytes.decode("utf-8")
        except UnicodeDecodeError:
            source = content_bytes.decode("utf-8", errors="replace")
        return _scan_tokens_fallback(file_path, source)

    return violations


def scan_file(file_path: Path, project_root: Optional[Path] = None) -> EncodingScanResult:
    """Scan a single source file for encoding, BOM, null byte, and disruptive character defects.

    Executes a dual-pass scan:
    1. Binary stream inspection: BOM detection, null byte scan, and strict UTF-8 decode.
    2. Lexical token inspection: token-level discrimination of code syntax against
       disruptive confusable characters while guaranteeing complete immunity for
       string literals and docstrings.

    Args:
        file_path: Path to the file to inspect.
        project_root: Optional project root path used to format relative paths.

    Returns:
        EncodingScanResult: Detailed diagnostic report with categorized defects.
    """
    if project_root is not None:
        try:
            rel_path = file_path.resolve().relative_to(project_root.resolve()).as_posix()
        except (ValueError, RuntimeError):
            try:
                rel_path = file_path.relative_to(project_root).as_posix()
            except (ValueError, RuntimeError):
                rel_path = file_path.as_posix()
    else:
        rel_path = file_path.as_posix()

    violations: List[EncodingViolation] = []
    bom_files: List[str] = []
    non_utf8_files: List[str] = []
    disruptive_files: List[str] = []

    try:
        content_bytes = file_path.read_bytes()
    except Exception as exc:
        v = EncodingViolation(
            file_path=file_path,
            violation_type="CORRUPT_UTF8",
            description=f"Failed to read file: {exc}",
        )
        violations.append(v)
        non_utf8_files.append(rel_path)
        return EncodingScanResult(
            encoding_check=False,
            scanned_files_count=1,
            violations=violations,
            non_utf8_files=non_utf8_files,
            encoding_check_error=f"Cannot read file {rel_path}: {exc}",
        )

    if is_utf8_bom(content_bytes):
        violations.append(
            EncodingViolation(
                file_path=file_path,
                violation_type="BOM",
                line_number=1,
                column=0,
                character="\ufeff",
                codepoint="U+FEFF",
                token_type="HEADER",
                description="UTF-8 Byte Order Mark (BOM) detected in file header",
            )
        )
        bom_files.append(rel_path)

    has_null, null_offset = has_null_bytes(content_bytes)
    if has_null:
        violations.append(
            EncodingViolation(
                file_path=file_path,
                violation_type="NULL_BYTE",
                column=null_offset,
                character="\x00",
                codepoint="U+0000",
                token_type="BINARY",
                description=f"Null byte (\\x00) corruption detected at byte offset {null_offset}",
            )
        )
        non_utf8_files.append(rel_path)

    is_utf8, utf8_err, err_offset = validate_binary_utf8(content_bytes)
    if not is_utf8:
        violations.append(
            EncodingViolation(
                file_path=file_path,
                violation_type="CORRUPT_UTF8",
                column=err_offset,
                token_type="BINARY",
                description=f"Corrupt non-UTF-8 byte sequence: {utf8_err}",
            )
        )
        if rel_path not in non_utf8_files:
            non_utf8_files.append(rel_path)
    elif not has_null:
        data_to_tokenize = content_bytes[len(UTF8_BOM) :] if is_utf8_bom(content_bytes) else content_bytes
        token_violations = scan_file_tokens(file_path, data_to_tokenize)
        if token_violations:
            violations.extend(token_violations)
            disruptive_files.append(rel_path)

    encoding_check = len(violations) == 0
    error_summary = None
    if not encoding_check:
        error_messages = [v.description for v in violations[:3]]
        error_summary = f"{rel_path}: " + "; ".join(error_messages)

    return EncodingScanResult(
        encoding_check=encoding_check,
        scanned_files_count=1,
        violations=violations,
        bom_files=bom_files,
        non_utf8_files=non_utf8_files,
        disruptive_files=disruptive_files,
        encoding_check_error=error_summary,
    )


def _iter_project_py_files(project_root: Path, cap: int = 500):
    """Yield up to `cap` project-owned .py files with in-place vendor directory pruning.

    Prunes vendor directories directly in os.walk dirnames to prevent descending
    into vendor subtrees, eliminating thousands of unnecessary filesystem I/O calls.

    Args:
        project_root: Root path of the project.
        cap: Maximum number of files to yield.

    Yields:
        Path: Project Python files.
    """
    count = 0
    resolved_root = project_root.resolve()
    for root, dirnames, filenames in os.walk(project_root):
        dirnames[:] = [d for d in dirnames if d not in _VENDOR_DIR_NAMES and not d.endswith(".egg-info")]
        for f in filenames:
            if f.lower().endswith(".py"):
                file_path = Path(root) / f
                try:
                    if file_path.resolve().is_relative_to(resolved_root):
                        yield file_path
                        count += 1
                        if count >= cap:
                            return
                except (ValueError, RuntimeError):
                    continue


def scan_project_encodings(project_root: Path, cap: int = 500) -> EncodingScanResult:
    """Scan all project Python source files up to cap for encoding integrity.

    Walks the directory hierarchy while pruning known vendor, virtual environment,
    session, and cache subtrees. Aggregates results across all scanned files and
    produces a consolidated EncodingScanResult.

    Args:
        project_root: Root directory of the target project.
        cap: Maximum number of Python files to inspect (default: 500).

    Returns:
        EncodingScanResult: Consolidated scan report with categorized defect files
            and concise error summary.
    """
    if not project_root.exists() or not project_root.is_dir():
        return EncodingScanResult(
            encoding_check=True,
            scanned_files_count=0,
            violations=[],
            bom_files=[],
            non_utf8_files=[],
            disruptive_files=[],
            encoding_check_error=None,
        )

    all_violations: List[EncodingViolation] = []
    bom_files: List[str] = []
    non_utf8_files: List[str] = []
    disruptive_files: List[str] = []
    scanned_count = 0

    for py_file in _iter_project_py_files(project_root, cap=cap):
        scanned_count += 1
        res = scan_file(py_file, project_root=project_root)
        if res.violations:
            all_violations.extend(res.violations)
        for f in res.bom_files:
            if f not in bom_files:
                bom_files.append(f)
        for f in res.non_utf8_files:
            if f not in non_utf8_files:
                non_utf8_files.append(f)
        for f in res.disruptive_files:
            if f not in disruptive_files:
                disruptive_files.append(f)

    encoding_check = len(bom_files) == 0 and len(non_utf8_files) == 0 and len(disruptive_files) == 0

    error_parts: List[str] = []
    if bom_files:
        sample = ", ".join(bom_files[:3])
        suffix = f" ... and {len(bom_files) - 3} more" if len(bom_files) > 3 else ""
        error_parts.append(f"UTF-8 BOM detected in {len(bom_files)} file(s): {sample}{suffix}")
    if non_utf8_files:
        sample = ", ".join(non_utf8_files[:3])
        suffix = f" ... and {len(non_utf8_files) - 3} more" if len(non_utf8_files) > 3 else ""
        error_parts.append(f"Corrupt/non-UTF-8/null bytes in {len(non_utf8_files)} file(s): {sample}{suffix}")
    if disruptive_files:
        sample = ", ".join(disruptive_files[:3])
        suffix = f" ... and {len(disruptive_files) - 3} more" if len(disruptive_files) > 3 else ""
        error_parts.append(f"Disruptive syntax characters in {len(disruptive_files)} file(s): {sample}{suffix}")

    encoding_check_error = "; ".join(error_parts) if error_parts else None

    return EncodingScanResult(
        encoding_check=encoding_check,
        scanned_files_count=scanned_count,
        violations=all_violations,
        bom_files=bom_files,
        non_utf8_files=non_utf8_files,
        disruptive_files=disruptive_files,
        encoding_check_error=encoding_check_error,
    )
