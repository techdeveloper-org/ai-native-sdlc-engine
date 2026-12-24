"""Unit and integration tests for the Level 0 Pre-Flight encoding validation engine.

Tests strict UTF-8 verification, BOM detection, null byte rejection, token-aware
code cleanliness, string/docstring immunity guarantees, and preflight node integration.
"""

from pathlib import Path

import pytest

from sdlc_engine.routing.flow_state import FlowState
from sdlc_engine.routing.step_keys import StepKeys
from sdlc_engine.security.encoding_scan import (
    UTF8_BOM,
    has_null_bytes,
    is_utf8_bom,
    scan_file,
    scan_file_tokens,
    scan_project_encodings,
    validate_binary_utf8,
)
from sdlc_engine.security.preflight_merge import preflight_guard_merge_node
from sdlc_engine.security.preflight_nodes import node_encoding_validation


class TestEncodingPrimitives:
    """Test binary primitive functions for BOM, null byte, and UTF-8 validation."""

    def test_is_utf8_bom(self) -> None:
        """Validate detection of UTF-8 Byte Order Mark headers across byte sequences."""
        assert is_utf8_bom(b"\xef\xbb\xbfprint('hello')") is True
        assert is_utf8_bom(b"print('hello')") is False
        assert is_utf8_bom(b"") is False
        assert is_utf8_bom(b"\xff\xfe") is False
        assert is_utf8_bom(b"\xfe\xff") is False

    def test_has_null_bytes(self) -> None:
        """Validate identification and offset reporting of binary null byte corruption."""
        has_null, offset = has_null_bytes(b"code\x00more_code")
        assert has_null is True
        assert offset == 4

        has_null_start, offset_start = has_null_bytes(b"\x00leading")
        assert has_null_start is True
        assert offset_start == 0

        has_null_clean, offset_clean = has_null_bytes(b"clean python code")
        assert has_null_clean is False
        assert offset_clean == -1

        has_null_empty, offset_empty = has_null_bytes(b"")
        assert has_null_empty is False
        assert offset_empty == -1

    def test_validate_binary_utf8(self) -> None:
        """Validate strict UTF-8 decoding verification and error offset extraction."""
        is_valid, err, offset = validate_binary_utf8("hello world 🚀".encode("utf-8"))
        assert is_valid is True
        assert err is None
        assert offset is None

        is_valid_corrupt, err_corrupt, offset_corrupt = validate_binary_utf8(b"hello \x80\x81 world")
        assert is_valid_corrupt is False
        assert err_corrupt is not None
        assert offset_corrupt == 6

        is_valid_empty, err_empty, offset_empty = validate_binary_utf8(b"")
        assert is_valid_empty is True
        assert err_empty is None
        assert offset_empty is None


class TestTokenScannerAndImmunity:
    """Test token-level cleanliness scanning and the Critical Immunity Rule."""

    def test_string_literal_and_docstring_immunity(self, tmp_path: Path) -> None:
        """Verify that internationalized characters and quotes in strings are immune."""
        source = (
            '"""Module docstring with “smart quotes”, café, and 你好."""\n\n'
            'def greet(name: str) -> str:\n'
            '    """Function docstring with math ∑, ∫, π and emojis 🚀."""\n'
            '    template = "Hello “{}” — welcome to 서울!"\n'
            '    comment_text = "# here is a comment with “quotes” and \u00a0"\n'
            '    return template.format(name)\n'
        )
        file_path = tmp_path / "immune_sample.py"
        file_path.write_text(source, encoding="utf-8")

        violations = scan_file_tokens(file_path, file_path.read_bytes())
        assert len(violations) == 0

    def test_disruptive_smart_quotes_in_syntax(self, tmp_path: Path) -> None:
        """Verify that smart curly quotes outside string literals are flagged."""
        source = "x = \u201chello\u201d\n"
        file_path = tmp_path / "smart_quotes.py"
        file_path.write_bytes(source.encode("utf-8"))

        violations = scan_file_tokens(file_path, file_path.read_bytes())
        assert len(violations) >= 1
        assert any(v.character in ("\u201c", "\u201d") for v in violations)

    def test_disruptive_single_smart_quotes_in_syntax(self, tmp_path: Path) -> None:
        """Verify that single smart curly quotes outside string literals are flagged."""
        source = "x = \u2018hello\u2019\n"
        file_path = tmp_path / "smart_single_quotes.py"
        file_path.write_bytes(source.encode("utf-8"))

        violations = scan_file_tokens(file_path, file_path.read_bytes())
        assert len(violations) >= 1
        assert any(v.character in ("\u2018", "\u2019") for v in violations)

    def test_disruptive_typographic_dashes_in_syntax(self, tmp_path: Path) -> None:
        """Verify that typographical en-dashes and em-dashes in code syntax are flagged."""
        source_en = "diff = 100 \u2013 20\n"
        file_path_en = tmp_path / "en_dash.py"
        file_path_en.write_bytes(source_en.encode("utf-8"))

        violations_en = scan_file_tokens(file_path_en, file_path_en.read_bytes())
        assert len(violations_en) >= 1
        assert any(v.character == "\u2013" for v in violations_en)

        source_em = "diff = 100 \u2014 20\n"
        file_path_em = tmp_path / "em_dash.py"
        file_path_em.write_bytes(source_em.encode("utf-8"))

        violations_em = scan_file_tokens(file_path_em, file_path_em.read_bytes())
        assert len(violations_em) >= 1
        assert any(v.character == "\u2014" for v in violations_em)

    def test_disruptive_non_breaking_spaces_in_syntax(self, tmp_path: Path) -> None:
        """Verify that non-breaking spaces (NBSP and narrow NBSP) in syntax are flagged."""
        source = "value\u00a0= 42\n"
        file_path = tmp_path / "nbsp.py"
        file_path.write_bytes(source.encode("utf-8"))

        violations = scan_file_tokens(file_path, file_path.read_bytes())
        assert len(violations) >= 1
        assert any(v.character == "\u00a0" for v in violations)

    def test_disruptive_zero_width_space_in_syntax(self, tmp_path: Path) -> None:
        """Verify that invisible zero-width spaces in executable code tokens are flagged."""
        source = "total\u200b_count = 10\n"
        file_path = tmp_path / "zwsp.py"
        file_path.write_bytes(source.encode("utf-8"))

        violations = scan_file_tokens(file_path, file_path.read_bytes())
        assert len(violations) >= 1
        assert any(v.character == "\u200b" for v in violations)

    def test_token_error_fallback_handling(self, tmp_path: Path) -> None:
        """Verify fallback lexical scanning when tokenizer raises tokenization errors."""
        source = "if True:\n    \u201cunterminated smart quote syntax\n"
        file_path = tmp_path / "syntax_error.py"
        file_path.write_bytes(source.encode("utf-8"))

        violations = scan_file_tokens(file_path, file_path.read_bytes())
        assert len(violations) >= 1
        assert any(v.character == "\u201c" for v in violations)


class TestFileAndProjectScan:
    """Test file-level and project-level scanning engines."""

    def test_scan_file_clean(self, tmp_path: Path) -> None:
        """Validate clean scan result for compliant Python source file."""
        code = "def add(a: int, b: int) -> int:\n    return a + b\n"
        file_path = tmp_path / "clean.py"
        file_path.write_text(code, encoding="utf-8")

        result = scan_file(file_path, project_root=tmp_path)
        assert result.encoding_check is True
        assert result.is_valid is True
        assert len(result.violations) == 0
        assert len(result.bom_files) == 0
        assert len(result.non_utf8_files) == 0
        assert len(result.disruptive_files) == 0
        assert result.encoding_check_error is None

    def test_scan_file_with_bom(self, tmp_path: Path) -> None:
        """Validate detection and categorization of UTF-8 BOM headers."""
        file_path = tmp_path / "with_bom.py"
        file_path.write_bytes(UTF8_BOM + b"value = 1\n")

        result = scan_file(file_path, project_root=tmp_path)
        assert result.encoding_check is False
        assert "with_bom.py" in result.bom_files
        assert any(v.violation_type == "BOM" for v in result.violations)

    def test_scan_file_with_null_bytes(self, tmp_path: Path) -> None:
        """Validate detection and categorization of binary null byte corruption."""
        file_path = tmp_path / "with_null.py"
        file_path.write_bytes(b"data = 1\x00\n")

        result = scan_file(file_path, project_root=tmp_path)
        assert result.encoding_check is False
        assert "with_null.py" in result.non_utf8_files
        assert any(v.violation_type == "NULL_BYTE" for v in result.violations)

    def test_scan_file_with_corrupt_bytes(self, tmp_path: Path) -> None:
        """Validate detection and categorization of invalid non-UTF8 byte streams."""
        file_path = tmp_path / "corrupt.py"
        file_path.write_bytes(b"# cp1252 byte: \x80\nvalue = 1\n")

        result = scan_file(file_path, project_root=tmp_path)
        assert result.encoding_check is False
        assert "corrupt.py" in result.non_utf8_files
        assert any(v.violation_type == "CORRUPT_UTF8" for v in result.violations)

    def test_scan_file_with_disruptive_token(self, tmp_path: Path) -> None:
        """Validate detection and categorization of disruptive syntax tokens."""
        file_path = tmp_path / "disruptive.py"
        file_path.write_bytes("res = 10 \u2013 2\n".encode("utf-8"))

        result = scan_file(file_path, project_root=tmp_path)
        assert result.encoding_check is False
        assert "disruptive.py" in result.disruptive_files
        assert any(v.violation_type == "DISRUPTIVE_CHAR" for v in result.violations)

    def test_scan_project_encodings_vendor_exclusion(self, tmp_path: Path) -> None:
        """Validate that vendor directories are pruned and ignored during project scan."""
        clean_file = tmp_path / "src" / "app.py"
        clean_file.parent.mkdir(parents=True, exist_ok=True)
        clean_file.write_text("x = 10\n", encoding="utf-8")

        venv_file = tmp_path / ".venv" / "bad.py"
        venv_file.parent.mkdir(parents=True, exist_ok=True)
        venv_file.write_bytes(UTF8_BOM + b"venv_bad = 1\n")

        node_file = tmp_path / "node_modules" / "bad.py"
        node_file.parent.mkdir(parents=True, exist_ok=True)
        node_file.write_bytes(b"\x00bad\n")

        result = scan_project_encodings(tmp_path, cap=500)
        assert result.encoding_check is True
        assert result.scanned_files_count == 1
        assert len(result.bom_files) == 0
        assert len(result.non_utf8_files) == 0

    def test_scan_project_encodings_with_violations(self, tmp_path: Path) -> None:
        """Validate consolidated reporting across multiple violation categories."""
        f_bom = tmp_path / "mod_bom.py"
        f_bom.write_bytes(UTF8_BOM + b"a = 1\n")

        f_corrupt = tmp_path / "mod_corrupt.py"
        f_corrupt.write_bytes(b"b = \x80\n")

        f_disruptive = tmp_path / "mod_disruptive.py"
        f_disruptive.write_bytes("c = \u201cvalue\u201d\n".encode("utf-8"))

        result = scan_project_encodings(tmp_path, cap=500)
        assert result.encoding_check is False
        assert "mod_bom.py" in result.bom_files
        assert "mod_corrupt.py" in result.non_utf8_files
        assert "mod_disruptive.py" in result.disruptive_files
        assert result.encoding_check_error is not None
        assert "UTF-8 BOM detected" in result.encoding_check_error
        assert "Corrupt/non-UTF-8/null bytes" in result.encoding_check_error
        assert "Disruptive syntax characters" in result.encoding_check_error


class TestNodeIntegration:
    """Test FlowState integration with node_encoding_validation and preflight_guard_merge_node."""

    def test_node_encoding_validation_pass(self, tmp_path: Path) -> None:
        """Validate state dictionary output when all project files pass encoding check."""
        f = tmp_path / "main.py"
        f.write_text("def run() -> None:\n    pass\n", encoding="utf-8")

        state: FlowState = {
            StepKeys.SESSION_ID: "test-session-001",
            StepKeys.PROJECT_ROOT: str(tmp_path),
        }
        updates = node_encoding_validation(state)

        assert updates[StepKeys.ENCODING_CHECK] is True
        assert updates[StepKeys.ENCODING_CHECK_ERROR] is None
        assert updates[StepKeys.ENCODING_BOM_FILES] == []
        assert updates[StepKeys.ENCODING_NON_UTF8_FILES] == []
        assert updates[StepKeys.ENCODING_DISRUPTIVE_FILES] == []

    def test_node_encoding_validation_fail(self, tmp_path: Path) -> None:
        """Validate state dictionary output when encoding violations are detected."""
        f = tmp_path / "bad.py"
        f.write_bytes(UTF8_BOM + b"x = 1\n")

        state: FlowState = {
            StepKeys.SESSION_ID: "test-session-002",
            StepKeys.PROJECT_ROOT: str(tmp_path),
        }
        updates = node_encoding_validation(state)

        assert updates[StepKeys.ENCODING_CHECK] is False
        assert updates[StepKeys.ENCODING_CHECK_ERROR] is not None
        assert "bad.py" in updates[StepKeys.ENCODING_BOM_FILES]

    def test_preflight_guard_merge_node_with_encoding_failure(self) -> None:
        """Validate preflight_guard_merge_node failure propagation when encoding check fails."""
        state: FlowState = {
            StepKeys.SESSION_ID: "test-session-003",
            StepKeys.UNICODE_CHECK: True,
            StepKeys.ENCODING_CHECK: False,
            StepKeys.ENCODING_CHECK_ERROR: "UTF-8 BOM detected in 1 file(s): bad.py",
            StepKeys.WINDOWS_PATH_CHECK: True,
        }
        updates = preflight_guard_merge_node(state)

        assert updates[StepKeys.PREFLIGHT_STATUS] == "FAILED"
        assert updates[StepKeys.AUTO_FIX_COMPLETE] is False
        assert any("Encoding check failed" in err for err in updates[StepKeys.PREFLIGHT_GUARD_ERRORS])

    def test_preflight_guard_merge_node_with_all_checks_passed(self) -> None:
        """Validate preflight_guard_merge_node success when encoding and all checks pass."""
        state: FlowState = {
            StepKeys.SESSION_ID: "test-session-004",
            StepKeys.UNICODE_CHECK: True,
            StepKeys.ENCODING_CHECK: True,
            StepKeys.WINDOWS_PATH_CHECK: True,
        }
        updates = preflight_guard_merge_node(state)

        assert updates[StepKeys.PREFLIGHT_STATUS] == "OK"
        assert updates[StepKeys.AUTO_FIX_COMPLETE] is True
        assert updates[StepKeys.PREFLIGHT_GUARD_ERRORS] == []


class TestTypographicQuoteWarning:
    """A closing typographic quote is warned about, never counted as a violation."""

    @pytest.mark.parametrize(
        "source, warned",
        [
            ('x = "a\u201d\n', True),
            ("x = 'a\u2019\n", True),
            ('x = """a\u201d\n', True),
            ('x = "a\n', False),
            ('x = "a\u201d"\n', False),
            ('x = \u201ca"\n', False),
        ],
    )
    def test_warning_only_for_unterminated_string_with_quote(
        self, tmp_path: Path, source: str, warned: bool
    ) -> None:
        """Warn when the reported line holds a typographic quote, and only then.

        Args:
            tmp_path: Temporary directory.
            source: File content.
            warned: Whether a warning is expected.
        """
        (tmp_path / "app.py").write_bytes(source.encode("utf-8"))
        result = scan_project_encodings(tmp_path)
        assert bool(result.quote_warnings) is warned
        if warned:
            assert result.encoding_check is True
            assert result.quote_warnings[0].endswith("app.py:1")

