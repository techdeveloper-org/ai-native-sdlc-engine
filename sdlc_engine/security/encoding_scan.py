"""Encoding validation and strict UTF-8 integrity scanning engine.

Level 0 Pre-Flight Guard scanner for the v3.0.0 Encoding Validation & Strict
UTF-8 Integrity Policy. The Python compiler decides which character breaks a
file; this module never guesses from a character list. A file is rewritten only
when the rewrite cannot change what a running program does.
"""

import codecs
import io
import logging
import re
import tokenize
import warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from sdlc_engine.security.path_scan import is_advisory_file
from sdlc_engine.security.scan_utils import VENDOR_DIR_NAMES, iter_project_py_files

_logger = logging.getLogger(__name__)

# ============================================================================
# BYTE ORDER MARK (BOM) CONSTANTS
# ============================================================================

UTF8_BOM: bytes = b"\xef\xbb\xbf"
UTF16_LE_BOM: bytes = b"\xff\xfe"
UTF16_BE_BOM: bytes = b"\xfe\xff"
UTF32_LE_BOM: bytes = b"\xff\xfe\x00\x00"
UTF32_BE_BOM: bytes = b"\x00\x00\xfe\xff"

ENCODING_SCAN_CAP: int = 5000

REPAIRABLE_SPACES = ("\u00a0", "\u202f")

MAX_SPACE_REPAIRS = 200

_CODEPOINT_IN_MESSAGE = re.compile(r"U\+([0-9A-F]{4,6})")

_UNTERMINATED_STRING = re.compile(r"unterminated .*string")

_TYPOGRAPHIC_QUOTES = frozenset("\u2018\u2019\u201c\u201d")

# The vendor prune list and the project file walk are owned by scan_utils. This
# module previously carried its own copy; a pruning fix applied to one side never
# reached the other. The private names are kept as aliases because tests and the
# recovery module import them by those names.
_VENDOR_DIR_NAMES: Set[str] = set(VENDOR_DIR_NAMES)

# ============================================================================
# DOMAIN EXCEPTIONS
# ============================================================================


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
        manual_only: True when the check failed and no file has a safe rewrite.
        quote_warnings: "path:line" notes on typographic quotes that may have left
            a string unterminated. They never fail the check.
    """

    encoding_check: bool = True
    scanned_files_count: int = 0
    violations: List[EncodingViolation] = field(default_factory=list)
    bom_files: List[str] = field(default_factory=list)
    non_utf8_files: List[str] = field(default_factory=list)
    disruptive_files: List[str] = field(default_factory=list)
    encoding_check_error: Optional[str] = None
    manual_only: bool = False
    quote_warnings: List[str] = field(default_factory=list)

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
            "encoding_manual_only": self.manual_only,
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


def strip_boms(data: bytes) -> bytes:
    """Remove every leading UTF-8 byte order mark.

    Args:
        data: Raw file content.

    Returns:
        bytes: Content starting at the first byte that is not part of a BOM.
    """
    while data.startswith(UTF8_BOM):
        data = data[len(UTF8_BOM) :]
    return data


def _decode_plain_utf8(body: bytes) -> Optional[str]:
    """Decode bytes that Python would also read as UTF-8.

    Args:
        body: File content without any leading BOM.

    Returns:
        Optional[str]: The text, or None for null bytes, invalid UTF-8 or a
            coding cookie naming another encoding, which changes how the file runs.
    """
    if b"\x00" in body:
        return None
    try:
        declared, _ = tokenize.detect_encoding(io.BytesIO(body).readline)
        return body.decode("utf-8") if codecs.lookup(declared).name == "utf-8" else None
    except (SyntaxError, UnicodeDecodeError, LookupError):
        return None


def blocking_character(source: str) -> Optional[Tuple[int, int, str]]:
    """Find the non-ASCII character that stops the source from compiling.

    Args:
        source: Decoded Python source.

    Returns:
        Optional[Tuple[int, int, str]]: 1-indexed line, 0-indexed column and the
            character, or None when the source compiles or fails for another reason.
    """
    if source.isascii():
        return None
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            compile(source, "<preflight>", "exec", dont_inherit=True)
    except SyntaxError as exc:
        match = _CODEPOINT_IN_MESSAGE.search(exc.msg or "")
        if match and exc.lineno:
            return exc.lineno, max((exc.offset or 1) - 1, 0), chr(int(match.group(1), 16))
    except (ValueError, RecursionError, MemoryError):
        return None
    return None


def typographic_quote_line(source: str) -> Optional[int]:
    """Find an unterminated string on a line that holds a typographic quote.

    A typographic quote closing a straight-quoted string gives an error that names
    no character, so ``blocking_character`` cannot see it. The quote is only a
    likely cause, which is why this is a warning and never a violation.

    Args:
        source: Decoded Python source.

    Returns:
        Optional[int]: 1-indexed line Python reports, or None.
    """
    if source.isascii():
        return None
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            compile(source, "<preflight>", "exec", dont_inherit=True)
    except SyntaxError as exc:
        lines = re.split(r"\r\n|\r|\n", source)
        if not _UNTERMINATED_STRING.match(exc.msg or "") or not 0 < (exc.lineno or 0) <= len(lines):
            return None
        return exc.lineno if _TYPOGRAPHIC_QUOTES.intersection(lines[exc.lineno - 1]) else None
    except (ValueError, RecursionError, MemoryError):
        return None
    return None


def _compiles(source: str) -> bool:
    """Report whether decoded source compiles.

    Args:
        source: Python source text.

    Returns:
        bool: True when compile accepts the source.
    """
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            compile(source, "<preflight>", "exec", dont_inherit=True)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return False
    return True


def _blocked_in_other_codec(body: bytes) -> Optional[Tuple[int, int, str]]:
    """Find why a file declaring another encoding does not compile.

    Args:
        body: Content without BOM whose coding cookie is not UTF-8.

    Returns:
        Optional[Tuple[int, int, str]]: Line, column and offending character; the
            character is empty when it cannot be identified. None when the file
            compiles, is ASCII, or fails for a reason unrelated to its encoding.
    """
    if body.isascii() or b"\x00" in body:
        return None
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            compile(body, "<preflight>", "exec", dont_inherit=True)
    except SyntaxError as exc:
        text = body.decode("utf-8", errors="replace")
        found = blocking_character(text)
        if found:
            return found
        if not (_CODEPOINT_IN_MESSAGE.search(exc.msg or "") or _compiles(text)):
            return None
        return exc.lineno or 1, max((exc.offset or 1) - 1, 0), ""
    except (ValueError, RecursionError, MemoryError):
        return None
    return None


def repair_spaces(source: str) -> Optional[str]:
    """Replace non-breaking spaces that stop a file from compiling.

    Indentation is left alone because it decides which block a line belongs to.

    Args:
        source: Decoded Python source.

    Returns:
        Optional[str]: Source that compiles, or None when nothing was replaced or
            the result still does not compile.
    """
    text = source
    for _ in range(MAX_SPACE_REPAIRS):
        found = blocking_character(text)
        if found is None:
            break
        line, column, char = found
        lines = re.split(r"(?<=\n)|(?<=\r)(?!\n)", text)
        if char not in REPAIRABLE_SPACES or line > len(lines):
            return None
        target = lines[line - 1]
        if target[column : column + 1] != char or not target[:column].strip():
            return None
        lines[line - 1] = target[:column] + " " + target[column + 1 :]
        text = "".join(lines)
    if text == source:
        return None
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            compile(text, "<preflight>", "exec", dont_inherit=True)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return None
    return text


def safe_rewrite(data: bytes) -> Optional[bytes]:
    """Return the only rewrite the auto-fix is allowed to make to a file.

    Args:
        data: Raw file content.

    Returns:
        Optional[bytes]: Content with leading BOMs removed and blocking
            non-breaking spaces replaced, or None when nothing may be changed.
    """
    body = strip_boms(data)
    source = _decode_plain_utf8(body)
    if source is None:
        return None
    repaired = repair_spaces(source)
    result = body if repaired is None else repaired.encode("utf-8")
    return None if result == data else result


def scan_file_tokens(file_path: Path, content_bytes: bytes) -> List[EncodingViolation]:
    """Report the character that stops a source file from compiling.

    A file that compiles has no violation, whatever it contains, so identifiers,
    strings and comments are never flagged.

    Args:
        file_path: Path to the target source file.
        content_bytes: Raw bytes of the UTF-8 source content.

    Returns:
        List[EncodingViolation]: At most one violation, the first blocking character.
    """
    source = _decode_plain_utf8(content_bytes)
    found = _blocked_in_other_codec(content_bytes) if source is None else blocking_character(source)
    if found is None:
        return []
    line, column, char = found
    codepoint = f"U+{ord(char):04X}" if char else None
    what = f"Character {codepoint}" if char else "The declared encoding"
    return [
        EncodingViolation(
            file_path=file_path,
            violation_type="DISRUPTIVE_CHAR",
            line_number=line,
            column=column,
            character=char or None,
            codepoint=codepoint,
            token_type="CODE",
            description=f"{what} at line {line}, column {column} stops the file compiling",
        )
    ]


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
    quote_warnings: List[str] = []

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
        data_to_tokenize = strip_boms(content_bytes)
        token_violations = scan_file_tokens(file_path, data_to_tokenize)
        if token_violations:
            violations.extend(token_violations)
            disruptive_files.append(rel_path)
        else:
            source = _decode_plain_utf8(data_to_tokenize)
            line = None if source is None else typographic_quote_line(source)
            if line:
                quote_warnings.append(f"Typographic quote on a line with an unterminated string: {rel_path}:{line}")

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
        manual_only=not encoding_check and safe_rewrite(content_bytes) is None,
        quote_warnings=quote_warnings,
    )


# The project file walk is owned by scan_utils. The private name is retained as
# an alias because tests and the recovery module import it by that name.
_iter_project_py_files = iter_project_py_files


def scan_project_encodings(project_root: Path, cap: int = ENCODING_SCAN_CAP) -> EncodingScanResult:
    """Scan all project Python source files up to cap for encoding integrity.

    Walks the directory hierarchy while pruning known vendor, virtual environment,
    session, and cache subtrees. Aggregates results across all scanned files and
    produces a consolidated EncodingScanResult.

    Args:
        project_root: Root directory of the target project.
        cap: Maximum number of Python files to inspect. A project with more
            files fails the check instead of passing partly scanned.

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
    quote_warnings: List[str] = []
    scanned_count = 0
    truncated = False
    fixable = False

    for py_file in _iter_project_py_files(project_root, cap=cap + 1):
        if scanned_count == cap:
            truncated = True
            break
        scanned_count += 1
        res = scan_file(py_file, project_root=project_root)
        if res.violations and is_advisory_file(py_file.relative_to(project_root).as_posix()):
            _logger.warning("Test file left as is: %s", res.encoding_check_error)
            continue
        for note in res.quote_warnings:
            _logger.warning("%s (warning only)", note)
            if not is_advisory_file(py_file.relative_to(project_root).as_posix()):
                quote_warnings.append(note)
        fixable = fixable or (not res.encoding_check and not res.manual_only)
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

    encoding_check = not (bom_files or non_utf8_files or disruptive_files or truncated)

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

    if truncated:
        error_parts.append(f"Scan incomplete: more than {cap} Python files, the rest were not checked")

    encoding_check_error = "; ".join(error_parts) if error_parts else None

    return EncodingScanResult(
        encoding_check=encoding_check,
        scanned_files_count=scanned_count,
        violations=all_violations,
        bom_files=bom_files,
        non_utf8_files=non_utf8_files,
        disruptive_files=disruptive_files,
        encoding_check_error=encoding_check_error,
        manual_only=not encoding_check and not fixable,
        quote_warnings=quote_warnings,
    )
