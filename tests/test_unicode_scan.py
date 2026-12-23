"""Tests for the pure text-integrity scanner."""

import pytest

from sdlc_engine.security.unicode_scan import detect_line_endings, scan_bytes


@pytest.mark.parametrize(
    "raw,expected",
    [(b"a\n", "lf"), (b"a\r\n", "crlf"), (b"a\r", "cr"), (b"a\r\nb\n", "mixed"), (b"a", "none")],
)
def test_line_ending_classification(raw, expected):
    """Each convention is classified from raw bytes."""
    assert detect_line_endings(raw) == expected


def test_character_findings():
    """Bidi, zero-width, control and replacement characters are all reported."""
    result = scan_bytes("a\u202e\u200b\x01\ufffd".encode("utf-8"))
    assert result.categories() == ["bidi", "control-char", "lossy", "zero-width"]
    assert result.lossy_substitution


def test_invalid_utf8_is_a_finding_not_an_exception():
    """Undecodable bytes are reported."""
    result = scan_bytes(b"\xff\xfe")
    assert not result.decoded
    assert "decode" in result.categories()
