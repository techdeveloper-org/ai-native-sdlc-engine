"""Acceptance cases for the v3.0.0 encoding auto-fix: never change what a program does."""

from pathlib import Path

import pytest

from sdlc_engine.routing.preflight_guard_routes import route_after_preflight_guard
from sdlc_engine.security.encoding_scan import UTF8_BOM, safe_rewrite, scan_project_encodings
from sdlc_engine.security.preflight_nodes import node_encoding_validation
from sdlc_engine.security.preflight_recovery import fix_preflight_guard_issues


def _utf8(text: str) -> bytes:
    """Encode test source as UTF-8.

    Args:
        text: Source text.

    Returns:
        bytes: Encoded source.
    """
    return text.encode("utf-8")


def _run(root: Path) -> dict:
    """Run the encoding check, then the auto-fix when it fails.

    Args:
        root: Project directory.

    Returns:
        dict: Final state.
    """
    state = {"project_root": str(root), "windows_path_check": True, "unicode_check": True}
    state.update(node_encoding_validation(dict(state)))
    if not state["encoding_check"]:
        state.update(fix_preflight_guard_issues(dict(state)))
    return state


@pytest.mark.parametrize(
    "source",
    [
        _utf8("x = \u201chello\u201d\n"),
        _utf8('t = (\u201ca", "b\u201d)\n'),
        _utf8('f(\u201ca) + g(b")\n'),
        _utf8("def f():\n    return\u200bx\n"),
        _utf8("a\u200bb = 1\n"),
        _utf8("if a:\n    b()\n\u00a0   c()\n"),
        _utf8("x\u00a0= 1\ndef f(:\n"),
        b"x = '\x93a\x94'\n",
        b"# coding: cp1252\ns = '\xe9'\n",
        UTF8_BOM + b"# coding: latin-1\nx = 1\n",
        UTF8_BOM + b"x = 1\x00\n",
        "x = 1\n".encode("utf-16"),
        b"# coding: utf-7\nx = 1 #+AAo-y = 2\n",
    ],
)
def test_unsafe_cases_are_reported_and_left_unchanged(tmp_path: Path, source: bytes) -> None:
    """Keep every byte of a file whose repair would be a guess.

    Args:
        tmp_path: Temporary project directory.
        source: File content.
    """
    target = tmp_path / "m.py"
    target.write_bytes(source)
    state = _run(tmp_path)
    assert target.read_bytes() == source
    if b"utf-7" not in source:
        assert state["encoding_check"] is False
        assert state["encoding_manual_only"] is True


@pytest.mark.parametrize(
    "source",
    [
        _utf8('v = 1\ns = f"{v:\u00a0>3}"\n'),
        _utf8('s = """a\r\n\u00a0\u200bb"""\r\n'),
        _utf8('s = "\u202e"  # \u2066\n'),
        _utf8("\uff58 = 1\n\u00e9 = 2\n"),
    ],
)
def test_compiling_files_are_never_flagged(tmp_path: Path, source: bytes) -> None:
    """Treat whatever Python accepts as valid.

    Args:
        tmp_path: Temporary project directory.
        source: File content.
    """
    (tmp_path / "m.py").write_bytes(source)
    assert scan_project_encodings(tmp_path).encoding_check is True
    assert safe_rewrite(source) is None


def test_zero_width_identifiers_are_never_merged(tmp_path: Path) -> None:
    """Never rewrite a ZWNJ identifier, whether or not this Python accepts it.

    Args:
        tmp_path: Temporary project directory.
    """
    source = _utf8("ab = 1\na\u200cb = 2\n")
    (tmp_path / "m.py").write_bytes(source)
    _run(tmp_path)
    assert (tmp_path / "m.py").read_bytes() == source


@pytest.mark.parametrize(
    "source, expected",
    [
        (_utf8('s = "\u2028"\nx\u00a0= 1\n'), _utf8('s = "\u2028"\nx = 1\n')),
        (_utf8('\u00e9 = "\u00e9"; x\u00a0= 1\r\n'), _utf8('\u00e9 = "\u00e9"; x = 1\r\n')),
        (_utf8('s = "\u00a0"; x =\u202f1\n'), _utf8('s = "\u00a0"; x = 1\n')),
        (UTF8_BOM + UTF8_BOM + b"x = 1\r\ny = 2\n", b"x = 1\r\ny = 2\n"),
    ],
)
def test_safe_cases_are_fixed_byte_exactly(tmp_path: Path, source: bytes, expected: bytes) -> None:
    """Change only the BOM or the blocking space.

    Args:
        tmp_path: Temporary project directory.
        source: Content before the fix.
        expected: Content after the fix.
    """
    target = tmp_path / "m.py"
    target.write_bytes(source)
    state = _run(tmp_path)
    assert target.read_bytes() == expected
    assert state["encoding_check"] is True
    assert safe_rewrite(expected) is None


def test_test_files_are_left_alone(tmp_path: Path) -> None:
    """Keep deliberate defects under tests/.

    Args:
        tmp_path: Temporary project directory.
    """
    fixture = tmp_path / "tests" / "fixtures" / "bad.py"
    fixture.parent.mkdir(parents=True)
    fixture.write_bytes(UTF8_BOM + b"x = 1\n")
    state = _run(tmp_path)
    assert state["encoding_check"] is True
    assert fixture.read_bytes() == UTF8_BOM + b"x = 1\n"


def test_truncated_scan_does_not_pass(tmp_path: Path) -> None:
    """Fail the check when files were left unscanned.

    Args:
        tmp_path: Temporary project directory.
    """
    for index in range(3):
        (tmp_path / f"m{index}.py").write_bytes(b"x = 1\n")
    result = scan_project_encodings(tmp_path, cap=2)
    assert result.encoding_check is False
    assert "Scan incomplete" in result.encoding_check_error
    assert result.manual_only is True


@pytest.mark.parametrize(
    "flags, expected",
    [
        ({"encoding_manual_only": True}, "level1_session"),
        ({"encoding_manual_only": False}, "ask_preflight_guard_fix"),
    ],
)
def test_manual_only_failures_are_not_retried(flags: dict, expected: str) -> None:
    """Skip the retry loop when nothing can be auto-fixed.

    Args:
        flags: Encoding routing flags.
        expected: Next node.
    """
    state = {"windows_path_check": True, "unicode_check": True, "encoding_check": False, **flags}
    assert route_after_preflight_guard(state) == expected


@pytest.mark.parametrize("cookie", ["utf8", "U8", "cp65001", "latin-1", "ascii"])
def test_broken_file_with_coding_cookie_is_reported(tmp_path: Path, cookie: str) -> None:
    """Fail a file that does not compile whatever encoding it declares.

    Args:
        tmp_path: Temporary project directory.
        cookie: Declared encoding name.
    """
    (tmp_path / "m.py").write_bytes(_utf8(f"# coding: {cookie}\nx\u00a0= 1\n"))
    assert scan_project_encodings(tmp_path).encoding_check is False


def test_bom_before_compatibility_letter_is_removed_without_rollback(tmp_path: Path) -> None:
    """Strip only whole BOMs, never the first byte of the code after them.

    Args:
        tmp_path: Temporary project directory.
    """
    body = _utf8("\ufb01 = 1\ndef f(:\n")
    (tmp_path / "m.py").write_bytes(UTF8_BOM + body)
    state = _run(tmp_path)
    assert (tmp_path / "m.py").read_bytes() == body
    assert state["preflight_fix_errors"] == []


@pytest.mark.parametrize("name", ["TEST_c.py", "a_test.PY"])
def test_test_files_are_recognised_in_any_case(tmp_path: Path, name: str) -> None:
    """Leave upper-case test file names alone too.

    Args:
        tmp_path: Temporary project directory.
        name: Test file name.
    """
    (tmp_path / name).write_bytes(UTF8_BOM + b"x = 1\n")
    _run(tmp_path)
    assert (tmp_path / name).read_bytes() == UTF8_BOM + b"x = 1\n"


def test_unrelated_syntax_error_in_other_codec_is_not_an_encoding_defect(tmp_path: Path) -> None:
    """Ignore a syntax error that a non-ASCII comment did not cause.

    Args:
        tmp_path: Temporary project directory.
    """
    (tmp_path / "m.py").write_bytes(_utf8("# coding: cp1252\n# \u00e9\ndef f(:\n"))
    assert scan_project_encodings(tmp_path).encoding_check is True
