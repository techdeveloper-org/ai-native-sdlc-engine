"""Drive-path analysis for the Level 0 Windows path check and its auto-fix.

Detection and fixing share this module so they cannot disagree. A decision is
made about a whole literal, never a fragment of one: a literal is either
converted completely, with the result proven to differ only in its separators,
or left byte-for-byte untouched and reported with a reason.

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
from typing import Dict, List, Optional, Set, Tuple, Union

ALLOW_MARKER = "path-ok"

_BS = chr(92)
_CANDIDATE = re.compile(r"(?<![A-Za-z0-9_\\?/])([A-Za-z]):\\")
_BARE_DRIVE_ROOT = re.compile(r"""(?<![A-Za-z0-9_\\?/])[A-Z]:\\+(?=["'])""")
_SEPARATORS = re.compile(r"\\+")
_REGEX_SYNTAX = re.compile(r"\\(?:[.^$*+?()\[\]{}|]|[AZ]$|[dDsSwWbB](?:[+*{?$]|\\[dDsSwWbB]))")
_SECOND_ITEM = re.compile(r"\s\\")
_EATEN_ESCAPE = re.compile(r"^[CcDdEeGg]:[\t\n\r\x08\x0b\x0c](?=\S)")
_DOUBLED_REGEX = re.compile(r"\\[dDsSwWbBAZ]|[$^]")
_MARKER = re.compile(r"(?<![\w-])" + ALLOW_MARKER + r"(?![\w-])")
_FORBIDDEN = re.compile(r'[<>:"|?*]')
_TOKEN_PARTS = re.compile(r"(?s)^([A-Za-z]*)(\"\"\"|'''|\"|')(.*)\2$")
_SENSITIVE_MODULES = ("re", "subprocess", "fnmatch")
_DOCSTRING_OWNERS = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
_VALUE_SENSITIVE_METHODS = frozenset(
    "startswith endswith split rsplit replace partition rpartition find rfind index count "
    "strip lstrip rstrip match fullmatch search sub subn compile findall finditer "
    "removeprefix removesuffix __eq__ __ne__ __contains__ fnmatch fnmatchcase".split()
)


@dataclass(frozen=True)
class Finding:
    """One drive path found in a source file.

    Attributes:
        line: 1-based line number.
        kind: ``str``, ``bytes``, ``fstring``, ``comment`` or ``unparsed``.
        fixable: True when the auto-fix can convert it safely.
        reason: Why it cannot be converted; empty when fixable.
        span: UTF-8 byte offsets of the text to replace when fixable.
        replacement: Replacement text for ``span``.
        value: New literal value the rewrite must produce, for ``str`` and ``bytes``.
    """

    line: int
    kind: str
    fixable: bool
    reason: str = ""
    span: Tuple[int, int] = (0, 0)
    replacement: str = ""
    value: Union[str, bytes, None] = None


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


def _sensitive_imports(tree: ast.AST) -> Tuple[Set[str], Set[str]]:
    """Resolve local names of modules and functions that consume exact characters.

    Args:
        tree: Parsed module.

    Returns:
        Tuple[Set[str], Set[str]]: Module aliases and directly imported function names.
    """
    modules = set(_SENSITIVE_MODULES)
    functions: Set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(a.asname for a in node.names if a.asname and a.name in _SENSITIVE_MODULES)
        elif isinstance(node, ast.ImportFrom) and node.module in _SENSITIVE_MODULES:
            functions.update(a.asname or a.name for a in node.names)
    return modules, functions


def _sensitive_expressions(tree: ast.AST) -> List[ast.AST]:
    """Collect the expressions whose exact characters change program behaviour.

    Args:
        tree: Parsed module.

    Returns:
        List[ast.AST]: Operands of comparisons, patterns, concatenations and matching calls.
    """
    modules, functions = _sensitive_imports(tree)
    roots: List[ast.AST] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare):
            roots.extend([node.left, *node.comparators])
        elif type(node).__name__ == "MatchValue":
            roots.append(node)
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            roots.extend([node.left, node.right])
        elif isinstance(node, ast.Call):
            arguments = [*node.args, *(k.value for k in node.keywords)]
            func = node.func
            if isinstance(func, ast.Name) and func.id in functions | _VALUE_SENSITIVE_METHODS:
                roots.extend(arguments)
            elif isinstance(func, ast.Attribute):
                owner = func.value.id if isinstance(func.value, ast.Name) else ""
                if func.attr in _VALUE_SENSITIVE_METHODS:
                    roots.extend([func.value, *arguments])
                elif owner in modules or (owner == "os" and func.attr in ("system", "popen")):
                    roots.extend(arguments)
    return roots


def _value_sensitive(tree: ast.AST) -> Set[int]:
    """Collect literals whose exact characters change program behaviour.

    A literal counts when it sits in such an expression itself, or is assigned
    to a name that does.

    Args:
        tree: Parsed module.

    Returns:
        Set[int]: ``id()`` of the sensitive constant nodes.
    """
    nodes = [inner for root in _sensitive_expressions(tree) for inner in ast.walk(root)]
    names = {n.id for n in nodes if isinstance(n, ast.Name)}
    for node in ast.walk(tree):
        if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None:
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(isinstance(t, ast.Name) and t.id in names for t in targets):
                nodes.extend(ast.walk(node.value))
    return {id(n) for n in nodes if isinstance(n, ast.Constant)}


def _rewrite_token(token: str) -> Optional[str]:
    """Convert the separators of one string token and prove the result.

    Args:
        token: Source text of a single string token.

    Returns:
        Optional[str]: New token text, or None when the value would change by
        anything other than its separators.
    """
    parts = _TOKEN_PARTS.match(token)
    if not parts:
        return None
    prefix, quote, body = parts.groups()
    pattern = r"\\+" if "r" in prefix.lower() else r"(?:\\\\)+|\\(?![\"'])"
    rewritten = prefix + quote + re.sub(pattern, "/", body) + quote
    try:
        old, new = ast.literal_eval(token), ast.literal_eval(rewritten)
    except (SyntaxError, ValueError):
        return None
    return rewritten if new == _with_forward_slashes(old) else None


def _with_forward_slashes(value: Union[str, bytes]) -> Union[str, bytes]:
    """Replace each run of backslashes with one forward slash.

    Args:
        value: Text or bytes.

    Returns:
        Union[str, bytes]: Converted value of the same type.
    """
    if isinstance(value, bytes):
        return _SEPARATORS.sub("/", value.decode("latin-1")).encode("latin-1")
    return _SEPARATORS.sub("/", value)


def _rewrite_literal(segment: str) -> Optional[str]:
    """Rewrite every string token inside one literal, including implicit concatenation.

    Args:
        segment: Exact source text of the literal node.

    Returns:
        Optional[str]: New source text, or None when any piece cannot be converted.
    """
    wrapped = "(" + segment + ")"
    starts = [0]
    for line in io.StringIO(wrapped, newline=""):
        starts.append(starts[-1] + len(line))
    edits = []
    for tok in tokenize.generate_tokens(io.StringIO(wrapped, newline="").readline):
        if tok.type != tokenize.STRING:
            continue
        rewritten = _rewrite_token(tok.string)
        if rewritten is None:
            return None
        edits.append((starts[tok.start[0] - 1] + tok.start[1], starts[tok.end[0] - 1] + tok.end[1], rewritten))
    for start, end, text in reversed(edits):
        wrapped = wrapped[:start] + text + wrapped[end:]
    return wrapped[1:-1] if edits else None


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
        if _first_path(re.sub(r"[\"']", " ", line)) is not None or _BARE_DRIVE_ROOT.search(line)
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
    raw = b"".join(lines)

    comments = _comments(source)
    allowed = {tok.start[0] for tok in comments if _MARKER.search(tok.string)}
    docstrings, sensitive = _docstring_nodes(tree), _value_sensitive(tree)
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
        if action == "none":
            continue
        if action == "fix" and id(node) in sensitive:
            action, reason = "report", "value is compared or matched, so changing it changes behaviour"
        start = offsets[node.lineno - 1] + node.col_offset
        end = offsets[node.end_lineno - 1] + node.end_col_offset
        replacement = _rewrite_literal(raw[start:end].decode("utf-8")) if action == "fix" else None
        if replacement is None:
            findings.append(Finding(node.lineno, kind, False, reason or "conversion would change the value"))
        else:
            value = _with_forward_slashes(node.value)
            findings.append(Finding(node.lineno, kind, True, "", (start, end), replacement, value))

    for tok in comments:
        row, column = tok.start
        match = _first_path(tok.string)
        if match is None or row in allowed:
            continue
        action, reason = classify_value(tok.string[match.start() :].rstrip())
        if action != "fix":
            findings.append(Finding(row, "comment", False, reason or "comment mixes a path with other text"))
            continue
        start = offsets[row - 1] + len(lines[row - 1].decode("utf-8")[:column].encode("utf-8"))
        text = tok.string[: match.start()] + _SEPARATORS.sub("/", tok.string[match.start() :])
        span = (start, start + len(tok.string.encode("utf-8")))
        findings.append(Finding(row, "comment", True, "", span, text))

    return sorted(findings, key=lambda f: (f.line, f.span))


def rewrite_source(source: str) -> Tuple[str, List[Finding], List[Finding]]:
    """Apply every safe conversion and verify the result against the original tree.

    Args:
        source: Python source without a byte order mark.

    Returns:
        Tuple[str, List[Finding], List[Finding]]: New source, findings fixed and
        findings left for a person. The source is returned unchanged when the
        rewritten tree differs from the original by more than the converted
        literal values.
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
        old_tree = ast.parse(source)
        expected: Dict[Tuple[int, int], Union[str, bytes]] = {f.span: f.value for f in fixed if f.value is not None}
        offsets = [0]
        for line in io.StringIO(source, newline=""):
            offsets.append(offsets[-1] + len(line.encode("utf-8")))
        for node in ast.walk(old_tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, (str, bytes)):
                span = (offsets[node.lineno - 1] + node.col_offset, offsets[node.end_lineno - 1] + node.end_col_offset)
                if span in expected:
                    node.value = expected[span]
        try:
            verified = ast.dump(ast.parse(updated)) == ast.dump(old_tree)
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
    path = PurePosixPath(rel_path)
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
