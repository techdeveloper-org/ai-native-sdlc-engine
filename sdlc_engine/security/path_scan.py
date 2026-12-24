"""Drive-path analysis for the Level 0 Windows path check and its auto-fix.

Detection and fixing share this module so they cannot disagree. Only comments
are rewritten. A path in a code string is reported and never changed, because no
static analysis can prove that a program does not depend on its characters. A
drive path written with forward slashes is only worth a warning, and so is an
eaten escape after a rarely used drive letter, which looks like ordinary text.

Drive paths are never spelled out literally in this module, because the module
is scanned by its own rule.
"""

import ast
import io
import re
import tokenize
import warnings
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import List, Optional, Set, Tuple

ALLOW_MARKER = "path-ok"

_BS = chr(92)
_CANDIDATE = re.compile(r"(?<![A-Za-z0-9_\\?/])([A-Za-z]):\\")
_BARE_DRIVE_ROOT = re.compile(r"""(?<![A-Za-z0-9_\\?/])[A-Z]:\\+(?=["'])""")
_SEPARATORS = re.compile(r"\\+")
_REGEX_SYNTAX = re.compile(r"\\(?:[.^$*+?()\[\]{}|]|[AZ]$|[dDsSwWbB](?:[+*{?$]|\\[dDsSwWbB]))")
_PROSE_PUNCTUATION = re.compile(r"""[,;:'"=]""")
_LONE_ESCAPE = re.compile(r"[ntr0bfv](?![\w.-])")
_NOT_BEFORE_SEPARATOR = tuple(",;'\"=([{")
_SPACED_FOLDERS = frozenset(
    {
        "program files",
        "program files (x86)",
        "my documents",
        "documents and settings",
        "application data",
        "local settings",
    }
)
_SECOND_ITEM = re.compile(r"\s\\")
_EATEN = r"\x07\t\n\r\x08\x0b\x0c"
_EATEN_ESCAPE = re.compile(rf"^[CcDdEeGg]:[{_EATEN}](?=\S)")
_MAYBE_EATEN = re.compile(rf"^[A-Za-z]:[{_EATEN}](?=[^\s\\])")
_SLASH_DRIVE = re.compile(r"""(?<![A-Za-z0-9_\\?/%])(?:[A-Za-z]:/(?=[\w.$~%{])|[A-Z]:/(?![^\s"']))""")
_DOUBLED_REGEX = re.compile(r"\\[dDsSwWbBAZ]|[$^]")
_MARKER = re.compile(r"(?<![\w-])" + ALLOW_MARKER + r"(?![\w-])")
_FORBIDDEN = re.compile(r'[<>:"|?*]')
_DOCSTRING_OWNERS = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
CODE_REASON = "code strings are never rewritten; use forward slashes or pathlib"


@dataclass(frozen=True)
class Finding:
    """One drive path found in a source file.

    Attributes:
        line: 1-based line number.
        kind: ``str``, ``bytes``, ``fstring``, ``comment`` or ``unparsed``.
        fixable: True for a comment the auto-fix can convert.
        reason: Why it is left to a person; empty when fixable.
        span: UTF-8 byte offsets of the comment to replace when fixable.
        replacement: Replacement text for ``span``.
    """

    line: int
    kind: str
    fixable: bool
    reason: str = ""
    span: Tuple[int, int] = (0, 0)
    replacement: str = ""


def _is_lookalike(value: str, match: re.Match) -> bool:
    """Report whether a drive-letter match is really an escape, a regex or a label.

    Args:
        value: Text the match was found in.
        match: Match of a drive letter, colon and backslash.

    Returns:
        bool: True when the match must be ignored.
    """
    after = value[match.end() :].lstrip(_BS)
    if not after:
        return match.group(1).islower()
    if after[0].isspace() or re.match(r"[dDsSwWbB][+*{?]", after):
        return True
    if match.group(1).islower() and after[0] in "ntr0bfv" and (len(after) == 1 or after[1] in " \t\r\n:=#"):
        return True
    first = re.split(r'[\\<>"|?]', after)[0]
    return first != ".." and not any(c.isalnum() for c in first)


def _first_path(value: str) -> Optional[re.Match]:
    """Find the first genuine drive path in a piece of text.

    Args:
        value: Text to search.

    Returns:
        Optional[re.Match]: The match, or None when there is no drive path.
    """
    return next((m for m in _CANDIDATE.finditer(value) if not _is_lookalike(value, m)), None)


def _runs_into_prose(tail: str) -> bool:
    """Report whether a comment path may be followed by text holding backslashes.

    Where a path ends inside a sentence cannot be decided in general, so these
    signs stop the conversion: a directory holding a space outside a well-known
    Windows folder name, a backslash directly after a quote, comma, semicolon,
    equals sign or opening bracket, and a one-letter escape after a punctuated
    name.

    Args:
        tail: Comment text from the drive letter to the end.

    Returns:
        bool: True when converting every backslash could change other text.
    """
    segments = _SEPARATORS.split(tail)
    if any(
        _PROSE_PUNCTUATION.search(before) and _LONE_ESCAPE.match(after)
        for before, after in zip(segments[1:], segments[2:])
    ):
        return True
    return any(
        segment.endswith(_NOT_BEFORE_SEPARATOR) or (len(segment.split()) > 1 and segment.lower() not in _SPACED_FOLDERS)
        for segment in segments[1:-1]
    )


def classify_value(value: str) -> Tuple[str, str]:
    """Decide what to do with a string value.

    Args:
        value: Evaluated value of a literal.

    Returns:
        Tuple[str, str]: ``("none", "")``, ``("fix", "")`` or ``("report", reason)``.
    """
    if _EATEN_ESCAPE.match(value):
        return "report", "an unescaped backslash became a control character"
    match = _first_path(value)
    if match is None:
        return "none", ""
    if match.start() != 0:
        return "report", "path is embedded in a longer string"
    if any(ord(c) < 32 for c in value):
        return "report", "string contains control characters"
    if _FORBIDDEN.search(value[2:]):
        return "report", "string holds more than one path"
    if _SECOND_ITEM.search(value):
        return "report", "string holds more than one path"
    if _REGEX_SYNTAX.search(value) or ("\\\\" in value[2:] and _DOUBLED_REGEX.search(value[2:])):
        return "report", "string looks like a regular expression"
    return "fix", ""


def _docstring_nodes(tree: ast.AST) -> Set[int]:
    """Collect the constant nodes that serve as docstrings.

    Args:
        tree: Parsed module.

    Returns:
        Set[int]: ``id()`` of each docstring node.
    """
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, _DOCSTRING_OWNERS) and node.body:
            first = node.body[0]
            if (
                isinstance(first, ast.Expr)
                and isinstance(first.value, ast.Constant)
                and isinstance(first.value.value, str)
            ):
                found.add(id(first.value))
    return found


def _comments(source: str) -> List[tokenize.TokenInfo]:
    """Return the comment tokens of a source text, stopping at the first lexing error.

    Args:
        source: Python source.

    Returns:
        List[tokenize.TokenInfo]: Comment tokens in order.
    """
    found = []
    try:
        for tok in tokenize.generate_tokens(io.StringIO(source, newline="").readline):
            if tok.type == tokenize.COMMENT:
                found.append(tok)
    except (tokenize.TokenError, IndentationError, SyntaxError):
        pass
    return found


def _unparsed_findings(source: str, reason: str = "file has a syntax error") -> List[Finding]:
    """Scan a file that does not parse; nothing in it is ever rewritten.

    Args:
        source: Python source that cannot be analysed as a tree.
        reason: Why it cannot.

    Returns:
        List[Finding]: One report-only finding per affected line.
    """
    return [
        Finding(number, "unparsed", False, reason)
        for number, line in enumerate(source.splitlines(), 1)
        if not _MARKER.search(line.partition("#")[2])
        and (_first_path(re.sub(r"[\"']", " ", line)) is not None or _BARE_DRIVE_ROOT.search(line))
    ]


def analyze_source(source: str) -> List[Finding]:
    """Find every drive path in a source text and decide whether it can be fixed.

    Docstrings are ignored, and any literal or comment on a line carrying the
    ``path-ok`` comment marker is exempt.

    Args:
        source: Python source without a byte order mark.

    Returns:
        List[Finding]: Findings ordered by line.
    """
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            tree = ast.parse(source)
            ast.dump(tree)
            return _analyze_tree(tree, source)
        except (SyntaxError, ValueError):
            return _unparsed_findings(source)
        except RecursionError:
            return _unparsed_findings(source, "file is too deeply nested to analyse")


def _analyze_tree(tree: ast.AST, source: str) -> List[Finding]:
    """Produce findings for a parsed source text.

    Args:
        tree: Parsed module.
        source: Text the tree was parsed from.

    Returns:
        List[Finding]: Findings ordered by line.
    """
    lines = [line.encode("utf-8") for line in io.StringIO(source, newline="")]
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))

    comments = _comments(source)
    allowed = {tok.start[0] for tok in comments if _MARKER.search(tok.string)}
    docstrings = _docstring_nodes(tree)
    in_fstring: Set[int] = set()
    findings: List[Finding] = []

    def exempt(node: ast.AST) -> bool:
        """Report whether any line of the node carries the allow marker.

        Args:
            node: Literal node.

        Returns:
            bool: True when the node is exempt.
        """
        return any(n in allowed for n in range(node.lineno, node.end_lineno + 1))

    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr):
            text = "".join(str(part.value) if isinstance(part, ast.Constant) else "x" for part in node.values)
            in_fstring.update(id(inner) for inner in ast.walk(node))
            if classify_value(text)[0] != "none" and not exempt(node):
                findings.append(Finding(node.lineno, "fstring", False, "f-strings are not rewritten"))

    for node in ast.walk(tree):
        if not isinstance(node, ast.Constant) or not isinstance(node.value, (str, bytes)):
            continue
        if id(node) in docstrings or id(node) in in_fstring or exempt(node):
            continue
        is_bytes = isinstance(node.value, bytes)
        kind = "bytes" if is_bytes else "str"
        action, reason = classify_value(node.value.decode("latin-1") if is_bytes else node.value)
        if action != "none":
            findings.append(Finding(node.lineno, kind, False, reason or CODE_REASON))

    for tok in comments:
        row, column = tok.start
        match = _first_path(tok.string)
        if match is None or row in allowed:
            continue
        tail = tok.string[match.start() :].rstrip()
        action, reason = classify_value(_SEPARATORS.sub(lambda _: _BS, tail))
        if action == "fix" and _runs_into_prose(tail):
            action, reason = "report", ""
        if action != "fix":
            findings.append(Finding(row, "comment", False, reason or "comment mixes a path with other text"))
            continue
        start = offsets[row - 1] + len(lines[row - 1].decode("utf-8")[:column].encode("utf-8"))
        text = tok.string[: match.start()] + _SEPARATORS.sub("/", tok.string[match.start() :])
        span = (start, start + len(tok.string.encode("utf-8")))
        findings.append(Finding(row, "comment", True, "", span, text))

    return sorted(findings, key=lambda f: (f.line, f.span))


def forward_slash_lines(source: str) -> List[int]:
    """Find the drive paths written with forward slashes.

    They work on Windows but not elsewhere, so they are warnings and never fail
    the check. Docstrings and ``path-ok`` lines are ignored.

    Args:
        source: Python source without a byte order mark.

    Returns:
        List[int]: Line numbers in order.
    """
    if ":/" not in source:
        return []
    comments = _comments(source)
    allowed = {tok.start[0] for tok in comments if _MARKER.search(tok.string)}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            tree = ast.parse(source)
        except (SyntaxError, ValueError, RecursionError):
            return [
                number
                for number, line in enumerate(source.splitlines(), 1)
                if _SLASH_DRIVE.search(line) and not _MARKER.search(line.partition("#")[2])
            ]

    found = {tok.start[0] for tok in comments if tok.start[0] not in allowed and _SLASH_DRIVE.search(tok.string)}
    docstrings = _docstring_nodes(tree)
    for node in ast.walk(tree):
        if not isinstance(node, ast.Constant) or not isinstance(node.value, (str, bytes)) or id(node) in docstrings:
            continue
        value = node.value.decode("latin-1") if isinstance(node.value, bytes) else node.value
        if _SLASH_DRIVE.search(value) and not allowed.intersection(range(node.lineno, node.end_lineno + 1)):
            found.add(node.lineno)
    return sorted(found)


def ambiguous_escape_lines(source: str) -> List[int]:
    """Find the literals that may be a path with a backslash eaten by an escape.

    For a drive letter other than C, D, E and G, the value reads the same as a
    label followed by a newline or a tab, whatever comes later, so it is a
    warning and never fails the check. Docstrings and ``path-ok`` lines are
    ignored, as are files that do not parse.

    Args:
        source: Python source without a byte order mark.

    Returns:
        List[int]: Line numbers in order.
    """
    if ":" + _BS not in source:
        return []
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            tree = ast.parse(source)
        except (SyntaxError, ValueError, RecursionError):
            return []

    allowed = {tok.start[0] for tok in _comments(source) if _MARKER.search(tok.string)}
    docstrings = _docstring_nodes(tree)
    found = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Constant) or not isinstance(node.value, (str, bytes)) or id(node) in docstrings:
            continue
        value = node.value.decode("latin-1") if isinstance(node.value, bytes) else node.value
        if (
            _MAYBE_EATEN.match(value)
            and classify_value(value)[0] == "none"
            and not allowed.intersection(range(node.lineno, node.end_lineno + 1))
        ):
            found.add(node.lineno)
    return sorted(found)


def rewrite_source(source: str) -> Tuple[str, List[Finding], List[Finding]]:
    """Convert the paths in comments and verify that the code is unchanged.

    Args:
        source: Python source without a byte order mark.

    Returns:
        Tuple[str, List[Finding], List[Finding]]: New source, findings fixed and
        findings left for a person. The source is returned unchanged if the
        rewrite would alter the syntax tree.
    """
    findings = analyze_source(source)
    fixed = [f for f in findings if f.fixable]
    left = [f for f in findings if not f.fixable]
    if not fixed:
        return source, [], left

    raw = source.encode("utf-8")
    for finding in sorted(fixed, key=lambda f: f.span, reverse=True):
        raw = raw[: finding.span[0]] + finding.replacement.encode("utf-8") + raw[finding.span[1] :]
    updated = raw.decode("utf-8")

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            verified = ast.dump(ast.parse(updated)) == ast.dump(ast.parse(source))
        except (SyntaxError, ValueError, RecursionError):
            verified = False

    if not verified:
        rejected = [Finding(f.line, f.kind, False, "rewrite failed verification") for f in fixed]
        return source, [], rejected + left
    return updated, fixed, left


def is_advisory_file(rel_path: str) -> bool:
    """Report whether a file holds tests, whose paths are usually deliberate fixtures.

    Args:
        rel_path: Project-relative path with forward slashes.

    Returns:
        bool: True when findings in the file warn but are never rewritten.
    """
    path = PurePosixPath(rel_path.lower())
    return (
        any(part in ("tests", "test") for part in path.parts[:-1])
        or path.name == "conftest.py"
        or path.name.startswith("test_")
        or path.name.endswith("_test.py")
    )


def has_drive_path(source: str) -> bool:
    """Report whether a Python source text hardcodes a Windows drive path.

    Args:
        source: Python source text.

    Returns:
        bool: True when at least one drive path is present.
    """
    return bool(analyze_source(source))
