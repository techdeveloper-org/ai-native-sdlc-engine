"""Text-integrity scanning for the Unicode and text-shape policy.

Pure domain module: it inspects bytes and returns findings. It performs no file
I/O, writes no logs, touches no graph state, and applies no file cap. Those
concerns belong to the adapter that calls it.

Every finding in this module is **report-only**. The scan result feeds new state
keys that describe what was observed; it does not influence the pass/fail
decision of the pre-flight guard. That separation is deliberate: the fixer has no
repair path for line endings or lossy substitutions, so treating these findings
as failures would make every sweep fail with nothing able to change the outcome.
"""

import re
from dataclasses import dataclass, field
from typing import Iterable, List, Tuple

BIDI_CODEPOINTS = frozenset(
    {
        "\u202a",
        "\u202b",
        "\u202c",
        "\u202d",
        "\u202e",
        "\u2066",
        "\u2067",
        "\u2068",
        "\u2069",
    }
)
"""Bidirectional control characters, including the Trojan-Source range."""

ZERO_WIDTH_CODEPOINTS = frozenset({"\u200b", "\u200c", "\u200d", "\ufeff"})
"""Invisible format characters that corrupt identifiers when pasted into code."""

REPLACEMENT_CHARACTER = "\ufffd"
"""The character produced by a lossy decode; its presence implies data loss."""

_CONTROL_CHAR_PATTERN = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")
"""C0 controls (excluding tab, LF, CR and form feeds) plus the C1 range."""


class UnicodeScanError(Exception):
    """Base class for text-integrity scan failures."""


class StrictDecodeError(UnicodeScanError):
    """Raised when bytes do not decode as UTF-8 under a strict policy."""


@dataclass(frozen=True)
class TextIntegrityFinding:
    """One text-integrity observation about a single file.

    Attributes:
        category: Short stable identifier, one of ``decode``, ``line-ending``,
            ``control-char``, ``bidi``, ``zero-width`` or ``lossy``.
        line: One-based line number, or 0 when the finding is file-wide.
        column: One-based column, or 0 when the finding is file-wide.
        codepoint: ``U+XXXX`` spelling of the offending character, empty when
            the finding is about structure rather than a character.
        detail: Human-readable explanation. Never contains file content.
    """

    category: str
    line: int
    column: int
    codepoint: str
    detail: str


@dataclass(frozen=True)
class TextIntegrityResult:
    """Aggregated outcome of scanning one file.

    Attributes:
        decoded: True when the bytes decoded as UTF-8 under the strict policy.
        lossy_substitution: True when a replacement character was observed,
            which means some earlier stage already lost data.
        line_endings: Observed convention, one of ``lf``, ``crlf``, ``mixed``,
            ``cr`` or ``none`` for a file with no line breaks.
        findings: Every observation made about the file.
    """

    decoded: bool
    lossy_substitution: bool
    line_endings: str
    findings: Tuple[TextIntegrityFinding, ...] = field(default_factory=tuple)

    def categories(self) -> List[str]:
        """Return the distinct finding categories present, sorted.

        Returns:
            List[str]: Sorted distinct categories.
        """
        return sorted({finding.category for finding in self.findings})


def detect_line_endings(raw: bytes) -> str:
    """Classify a file's line-ending convention.

    Args:
        raw: Raw file bytes.

    Returns:
        str: ``lf``, ``crlf``, ``mixed``, ``cr`` or ``none``.
    """
    crlf = raw.count(b"\r\n")
    lone_lf = raw.count(b"\n") - crlf
    lone_cr = raw.count(b"\r") - crlf

    if crlf and (lone_lf or lone_cr):
        return "mixed"
    if crlf:
        return "crlf"
    if lone_lf:
        return "lf"
    if lone_cr:
        return "cr"
    return "none"


def _scan_line_endings(raw: bytes) -> Iterable[TextIntegrityFinding]:
    """Yield a finding when a file mixes line-ending conventions.

    Args:
        raw: Raw file bytes.

    Yields:
        TextIntegrityFinding: One finding for a mixed convention, otherwise none.
    """
    convention = detect_line_endings(raw)
    if convention == "mixed":
        yield TextIntegrityFinding(
            category="line-ending",
            line=0,
            column=0,
            codepoint="",
            detail="file mixes CRLF with LF or CR line endings",
        )


def _scan_characters(text: str) -> Iterable[TextIntegrityFinding]:
    """Yield findings for control, bidi and zero-width characters.

    Scans every character regardless of lexical context. A bidi override inside
    a string literal is still a Trojan-Source risk, so no token class is exempt.

    Args:
        text: Decoded file text.

    Yields:
        TextIntegrityFinding: One finding per matched character.
    """
    line = 1
    column = 1
    for character in text:
        if character == "\n":
            line += 1
            column = 1
            continue
        if character in BIDI_CODEPOINTS:
            yield TextIntegrityFinding(
                category="bidi",
                line=line,
                column=column,
                codepoint="U+%04X" % ord(character),
                detail="bidirectional control character",
            )
        elif character in ZERO_WIDTH_CODEPOINTS:
            yield TextIntegrityFinding(
                category="zero-width",
                line=line,
                column=column,
                codepoint="U+%04X" % ord(character),
                detail="invisible format character",
            )
        elif character == REPLACEMENT_CHARACTER:
            yield TextIntegrityFinding(
                category="lossy",
                line=line,
                column=column,
                codepoint="U+FFFD",
                detail="replacement character indicates an earlier lossy decode",
            )
        elif _CONTROL_CHAR_PATTERN.match(character):
            yield TextIntegrityFinding(
                category="control-char",
                line=line,
                column=column,
                codepoint="U+%04X" % ord(character),
                detail="C0 or C1 control character outside executable structure",
            )
        column += 1


def scan_bytes(raw: bytes, *, source_label: str = "") -> TextIntegrityResult:
    """Inspect raw file bytes for text-integrity problems.

    Decoding is strict. Bytes that do not decode produce a ``decode`` finding
    rather than a partially decoded string, so nothing downstream can mistake a
    lossy read for clean content.

    Args:
        raw: Raw file bytes.
        source_label: Caller-supplied label used only in ``detail`` strings. It
            must never be file content.

    Returns:
        TextIntegrityResult: The findings for this file. Never raises; a decode
            failure is reported as a finding.
    """
    findings: List[TextIntegrityFinding] = list(_scan_line_endings(raw))

    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        findings.append(
            TextIntegrityFinding(
                category="decode",
                line=0,
                column=getattr(exc, "start", 0),
                codepoint="",
                detail=(
                    "bytes are not valid UTF-8 at offset %d%s"
                    % (
                        getattr(exc, "start", 0),
                        " (%s)" % source_label if source_label else "",
                    )
                ),
            )
        )
        return TextIntegrityResult(
            decoded=False,
            lossy_substitution=False,
            line_endings=detect_line_endings(raw),
            findings=tuple(findings),
        )

    findings.extend(_scan_characters(text))
    lossy = any(finding.category == "lossy" for finding in findings)

    return TextIntegrityResult(
        decoded=True,
        lossy_substitution=lossy,
        line_endings=detect_line_endings(raw),
        findings=tuple(findings),
    )
