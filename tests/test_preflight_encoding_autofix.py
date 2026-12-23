"""Triad test suite for Policy #2 Transactional Auto-Fix and Rollback Hardening.

Verifies:
1. Positive Cases:
   - Lossless UTF-8 BOM stripping in standalone mode (session_id=None).
   - Token-constrained disruptive syntax normalization with absolute string/docstring immunity.
   - Combined BOM and disruptive syntax remediation in a single file.
   - Transactional execution with BackupManager: backup creation and unified diff generation.
   - Enhanced failed check presentation in ask_preflight_guard_fix.
2. Negative Cases:
   - Fail-closed rollback on BOM verification failure.
   - Fail-closed rollback on syntax compilation failure.
   - Fail-closed abortion when backup creation returns False.
   - Rejection and manual developer review flagging for null bytes and corrupt non-UTF-8.
3. Edge Cases:
   - Batch file isolation with mixed clean, BOM, disruptive, and corrupt files.
   - Lossless BOM stripping on otherwise empty files.
   - Multiline docstrings with international scripts and symbols preserved byte-identical.
   - Retry budget enforcement at MAX_PREFLIGHT_ATTEMPTS.
"""

from pathlib import Path
from typing import Any, Dict
import pytest

from sdlc_engine.security.encoding_scan import UTF8_BOM, scan_file
from sdlc_engine.security.preflight_recovery import (
    ask_preflight_guard_fix,
    fix_preflight_guard_issues,
)
from sdlc_engine.session.backup_manager import BackupManager


class TestEncodingAutoFixPositive:
    """Positive test cases verifying successful transactional repairs and docstring immunity."""

    def test_standalone_lossless_bom_stripping(self, tmp_path: Path) -> None:
        """Verify that UTF-8 BOM headers are stripped losslessly in standalone mode without session_id."""
        target_file = tmp_path / "bom_module.py"
        target_file.write_bytes(UTF8_BOM + b"x = 100\ny = 200\n")

        state: Dict[str, Any] = {
            "session_id": None,
            "project_root": str(tmp_path),
            "encoding_check": False,
            "encoding_bom_files": [str(target_file)],
            "encoding_disruptive_files": [],
            "encoding_non_utf8_files": [],
        }

        result = fix_preflight_guard_issues(state)

        assert result["auto_fix_complete"] is True
        assert len(result["preflight_fix_errors"]) == 0
        assert result["encoding_check"] is True
        assert result["encoding_bom_files"] == []
        assert target_file.read_bytes() == b"x = 100\ny = 200\n"

        post_scan = scan_file(target_file, project_root=tmp_path)
        assert post_scan.encoding_check is True

    def test_standalone_token_constrained_syntax_normalization_with_docstring_immunity(
        self, tmp_path: Path
    ) -> None:
        """Verify that disruptive syntax characters are normalized while docstrings and strings remain byte-identical."""
        target_file = tmp_path / "syntax_module.py"
        source_code = (
            '"""Module docstring with \u201csmart quotes\u201d, \u00a0 NBSP, and non-Latin: \u65e5\u672c\u8a9e."""\n\n'
            'MESSAGE = "String literal with \u2018single quotes\u2019 and \u00a0 spaces"\n'
            '# Comment with \u201cquotes\u201d and \u00a0 NBSP\n'
            'total\u00a0=\u00a042\n'
        )
        target_file.write_text(source_code, encoding="utf-8")

        state: Dict[str, Any] = {
            "session_id": None,
            "project_root": str(tmp_path),
            "encoding_check": False,
            "encoding_bom_files": [],
            "encoding_disruptive_files": [str(target_file)],
            "encoding_non_utf8_files": [],
        }

        result = fix_preflight_guard_issues(state)

        assert result["auto_fix_complete"] is True
        assert len(result["preflight_fix_errors"]) == 0
        assert result["encoding_check"] is True
        assert result["encoding_disruptive_files"] == []

        repaired = target_file.read_text(encoding="utf-8")
        assert '"""Module docstring with \u201csmart quotes\u201d, \u00a0 NBSP, and non-Latin: \u65e5\u672c\u8a9e."""' in repaired
        assert 'MESSAGE = "String literal with \u2018single quotes\u2019 and \u00a0 spaces"' in repaired
        assert '# Comment with \u201cquotes\u201d and \u00a0 NBSP' in repaired
        assert "total = 42\n" in repaired
        compile(repaired, str(target_file), "exec")

    def test_combined_bom_and_disruptive_syntax_remediation(self, tmp_path: Path) -> None:
        """Verify that a file containing both BOM headers and disruptive syntax tokens is fully repaired."""
        target_file = tmp_path / "combined_module.py"
        raw_payload = UTF8_BOM + (
            '"""Docstring intact."""\n'
            'val\u00a0=\u00a099\n'
        ).encode("utf-8")
        target_file.write_bytes(raw_payload)

        state: Dict[str, Any] = {
            "session_id": None,
            "project_root": str(tmp_path),
            "encoding_check": False,
            "encoding_bom_files": [str(target_file)],
            "encoding_disruptive_files": [str(target_file)],
            "encoding_non_utf8_files": [],
        }

        result = fix_preflight_guard_issues(state)

        assert result["auto_fix_complete"] is True
        assert result["encoding_check"] is True
        assert result["encoding_bom_files"] == []
        assert result["encoding_disruptive_files"] == []

        final_bytes = target_file.read_bytes()
        assert not final_bytes.startswith(UTF8_BOM)
        final_text = final_bytes.decode("utf-8")
        assert "val = 99\n" in final_text
        compile(final_text, str(target_file), "exec")

    def test_transactional_backup_and_diff_generation_with_backup_manager(
        self, tmp_path: Path
    ) -> None:
        """Verify that BackupManager creates pre-mutation backups and produces unified diffs."""
        session_id = "test-session-encoding-tx-1"
        backup_dir = tmp_path / "backup_store"
        target_file = tmp_path / "tx_module.py"
        target_file.write_bytes(UTF8_BOM + b"flag\xc2\xa0=\xc2\xa0True\n")

        state: Dict[str, Any] = {
            "session_id": session_id,
            "backup_base_dir": str(backup_dir),
            "project_root": str(tmp_path),
            "encoding_check": False,
            "encoding_bom_files": [str(target_file)],
            "encoding_disruptive_files": [str(target_file)],
            "encoding_non_utf8_files": [],
        }

        result = fix_preflight_guard_issues(state)

        assert result["auto_fix_complete"] is True
        assert result["encoding_check"] is True

        bm = BackupManager(session_id, backup_base_dir=str(backup_dir))
        history = bm.get_backup_history(str(target_file))
        assert len(history) >= 1

        diff_files = list(bm.diff_dir.glob("*.diff"))
        assert len(diff_files) >= 1
        diff_text = diff_files[0].read_text(encoding="utf-8")
        assert len(diff_text) > 0

    def test_ask_preflight_guard_fix_breakdown_presentation(self) -> None:
        """Verify that ask_preflight_guard_fix renders detailed breakdowns for BOM, disruptive, and corrupt files."""
        state: Dict[str, Any] = {
            "preflight_retry_count": 0,
            "unicode_check": True,
            "encoding_check": False,
            "windows_path_check": True,
            "encoding_check_error": "Violations found",
            "encoding_bom_files": ["pkg/bom1.py", "pkg/bom2.py"],
            "encoding_disruptive_files": ["pkg/syntax1.py"],
            "encoding_non_utf8_files": ["pkg/corrupt1.py"],
        }

        res = ask_preflight_guard_fix(state)
        failed_msgs = "\n".join(res["preflight_failed_checks"])

        assert "UTF-8 BOM headers (2 files, auto-fixable)" in failed_msgs
        assert "Disruptive syntax tokens (1 files, auto-fixable)" in failed_msgs
        assert "Corrupt/binary/null bytes (1 files, MANUAL REVIEW REQUIRED)" in failed_msgs


class TestEncodingAutoFixNegative:
    """Negative test cases verifying fail-closed rollbacks and error reporting."""

    def test_bom_verification_failure_triggers_fail_closed_rollback(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Verify that a verification failure after BOM removal triggers an immediate rollback."""
        target_file = tmp_path / "bom_fail.py"
        original_bytes = UTF8_BOM + b"x = 50\n"
        target_file.write_bytes(original_bytes)

        from sdlc_engine.security import preflight_recovery

        real_scan_file = preflight_recovery.scan_file

        def mocked_scan_file(p: Path, *args: Any, **kwargs: Any) -> Any:
            """Simulate verification scan failure by reporting synthetic residual BOM.

            Args:
                p: File path inspected.
                *args: Variable positional arguments passed to real_scan_file.
                **kwargs: Variable keyword arguments passed to real_scan_file.

            Returns:
                EncodingScanResult with simulated BOM violation.
            """
            res = real_scan_file(p, *args, **kwargs)
            if p.name == "bom_fail.py":
                res.bom_files = [p.as_posix()]
            return res

        monkeypatch.setattr(preflight_recovery, "scan_file", mocked_scan_file)

        state: Dict[str, Any] = {
            "session_id": None,
            "project_root": str(tmp_path),
            "encoding_check": False,
            "encoding_bom_files": [str(target_file)],
            "encoding_disruptive_files": [],
            "encoding_non_utf8_files": [],
        }

        result = fix_preflight_guard_issues(state)

        assert result["auto_fix_complete"] is False
        assert any("BOM fix validation failed" in err for err in result["preflight_fix_errors"])
        assert target_file.read_bytes() == original_bytes

    def test_disruptive_syntax_compile_failure_triggers_fail_closed_rollback(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Verify that a syntax compilation error post-normalization triggers an immediate rollback."""
        target_file = tmp_path / "syntax_fail.py"
        original_bytes = b"bad\xc2\xa0=\xc2\xa01\n"
        target_file.write_bytes(original_bytes)

        real_compile = compile

        def selective_compile(source: Any, filename: str, mode: str, *args: Any, **kwargs: Any) -> Any:
            """Simulate Python compiler syntax failure on specific target test file.

            Args:
                source: Source string or AST to compile.
                filename: File path string being compiled.
                mode: Compilation mode ('exec', 'eval', etc.).
                *args: Additional positional arguments.
                **kwargs: Additional keyword arguments.

            Returns:
                Compiled code object.

            Raises:
                SyntaxError: For the target failure test file.
            """
            if filename == str(target_file):
                raise SyntaxError("Simulated syntax compilation error")
            return real_compile(source, filename, mode, *args, **kwargs)

        monkeypatch.setattr("builtins.compile", selective_compile)

        state: Dict[str, Any] = {
            "session_id": None,
            "project_root": str(tmp_path),
            "encoding_check": False,
            "encoding_bom_files": [],
            "encoding_disruptive_files": [str(target_file)],
            "encoding_non_utf8_files": [],
        }

        result = fix_preflight_guard_issues(state)

        assert result["auto_fix_complete"] is False
        assert any("Syntax validation failed" in err for err in result["preflight_fix_errors"])
        assert target_file.read_bytes() == original_bytes

    def test_backup_creation_failure_aborts_fail_closed(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Verify that auto-fix immediately aborts fail-closed without modifying the file when backup fails."""
        target_file = tmp_path / "backup_abort.py"
        original_bytes = UTF8_BOM + b"a = 1\n"
        target_file.write_bytes(original_bytes)

        monkeypatch.setattr(BackupManager, "backup_file", lambda self, *args, **kwargs: False)

        state: Dict[str, Any] = {
            "session_id": "test-session-abort",
            "backup_base_dir": str(tmp_path / "backups"),
            "project_root": str(tmp_path),
            "encoding_check": False,
            "encoding_bom_files": [str(target_file)],
            "encoding_disruptive_files": [],
            "encoding_non_utf8_files": [],
        }

        result = fix_preflight_guard_issues(state)

        assert result["auto_fix_complete"] is False
        assert any("Backup failed" in err for err in result["preflight_fix_errors"])
        assert target_file.read_bytes() == original_bytes

    def test_non_utf8_corrupt_files_require_manual_review(self, tmp_path: Path) -> None:
        """Verify that files with null bytes or corrupt binary sequences are flagged for manual review."""
        null_file = tmp_path / "null_byte.py"
        null_file.write_bytes(b"x = 1\n\x00\x00\ny = 2\n")

        corrupt_file = tmp_path / "bad_bytes.py"
        corrupt_file.write_bytes(b"data = b'\x80\x81\x82'\n\xff\xfe invalid\n")

        state: Dict[str, Any] = {
            "session_id": None,
            "project_root": str(tmp_path),
            "encoding_check": False,
            "encoding_bom_files": [],
            "encoding_disruptive_files": [],
            "encoding_non_utf8_files": [str(null_file), str(corrupt_file)],
        }

        result = fix_preflight_guard_issues(state)

        assert result["auto_fix_complete"] is False
        assert result["encoding_check"] is False
        assert len(result["encoding_non_utf8_files"]) == 2
        assert any("requires MANUAL review" in err for err in result["preflight_fix_errors"])


class TestEncodingAutoFixEdgeCases:
    """Edge-case tests covering mixed batches, empty files, and complex Unicode payloads."""

    def test_mixed_files_batch_isolation(self, tmp_path: Path) -> None:
        """Verify that batch processing repairs fixable files while flagging unfixable ones with per-file isolation."""
        file_clean = tmp_path / "clean.py"
        file_clean.write_text("clean_var = 10\n", encoding="utf-8")

        file_bom = tmp_path / "bom.py"
        file_bom.write_bytes(UTF8_BOM + b"bom_var = 20\n")

        file_disruptive = tmp_path / "disruptive.py"
        file_disruptive.write_text("dis\u00a0=\u00a030\n", encoding="utf-8")

        file_corrupt = tmp_path / "corrupt.py"
        file_corrupt.write_bytes(b"bad_var\x00 = 40\n")

        state: Dict[str, Any] = {
            "session_id": None,
            "project_root": str(tmp_path),
            "unicode_check": True,
            "windows_path_check": True,
            "encoding_check": False,
            "encoding_bom_files": [str(file_bom)],
            "encoding_disruptive_files": [str(file_disruptive)],
            "encoding_non_utf8_files": [str(file_corrupt)],
        }

        result = fix_preflight_guard_issues(state)

        assert file_clean.read_text(encoding="utf-8") == "clean_var = 10\n"
        assert file_bom.read_bytes() == b"bom_var = 20\n"
        assert file_disruptive.read_text(encoding="utf-8") == "dis = 30\n"
        assert file_corrupt.read_bytes() == b"bad_var\x00 = 40\n"

        assert result["encoding_bom_files"] == []
        assert result["encoding_disruptive_files"] == []
        assert len(result["encoding_non_utf8_files"]) == 1
        assert result["auto_fix_complete"] is False

    def test_empty_file_with_bom_stripped_cleanly(self, tmp_path: Path) -> None:
        """Verify that an empty file containing only a BOM is stripped cleanly to a 0-byte file."""
        target_file = tmp_path / "empty_with_bom.py"
        target_file.write_bytes(UTF8_BOM)

        state: Dict[str, Any] = {
            "session_id": None,
            "project_root": str(tmp_path),
            "encoding_check": False,
            "encoding_bom_files": [str(target_file)],
            "encoding_disruptive_files": [],
            "encoding_non_utf8_files": [],
        }

        result = fix_preflight_guard_issues(state)

        assert result["auto_fix_complete"] is True
        assert target_file.read_bytes() == b""
        assert target_file.stat().st_size == 0

    def test_multiline_docstring_with_international_scripts_preserved(self, tmp_path: Path) -> None:
        """Verify that complex multiline docstrings with international scripts and symbols are preserved byte-for-byte."""
        target_file = tmp_path / "international_docstring.py"
        payload = (
            'r"""\n'
            'Universal Multilingual Contract Header.\n'
            'Arabic: \u0645\u0631\u062d\u0628\u0627 \u0628\u0643\u0645\n'
            'Devanagari: \u0928\u092e\u0938\u094d\u0924\u0947 \u0926\u0941\u0928\u093f\u092f\u093e\n'
            'Chinese: \u4f60\u597d\uff0c\u4e16\u754c\n'
            'Mathematical Symbols: \u2211 \u222b \u2202x \u2248 \u221e \u03c0 \u03bb\n'
            'Quotes: \u2018single\u2019 and \u201cdouble\u201d\n'
            '"""\n\n'
            'status\u00a0=\u00a0"ACTIVE"\n'
        )
        target_file.write_text(payload, encoding="utf-8")

        state: Dict[str, Any] = {
            "session_id": None,
            "project_root": str(tmp_path),
            "encoding_check": False,
            "encoding_bom_files": [],
            "encoding_disruptive_files": [str(target_file)],
            "encoding_non_utf8_files": [],
        }

        result = fix_preflight_guard_issues(state)

        assert result["auto_fix_complete"] is True
        remediated = target_file.read_text(encoding="utf-8")
        assert 'Arabic: \u0645\u0631\u062d\u0628\u0627 \u0628\u0643\u0645' in remediated
        assert 'Devanagari: \u0928\u092e\u0938\u094d\u0924\u0947 \u0926\u0941\u0928\u093f\u092f\u093e' in remediated
        assert 'Chinese: \u4f60\u597d\uff0c\u4e16\u754c' in remediated
        assert 'Mathematical Symbols: \u2211 \u222b \u2202x \u2248 \u221e \u03c0 \u03bb' in remediated
        assert 'status = "ACTIVE"\n' in remediated
        compile(remediated, str(target_file), "exec")

    def test_retry_count_exceeding_max_preflight_attempts_forces_continue(self) -> None:
        """Verify that exceeding MAX_PREFLIGHT_ATTEMPTS terminates the retry loop and forces continuation."""
        state: Dict[str, Any] = {
            "preflight_retry_count": 3,
            "unicode_check": True,
            "encoding_check": False,
            "windows_path_check": True,
            "encoding_check_error": "Residual encoding defects",
        }

        res = ask_preflight_guard_fix(state)

        assert res["preflight_user_choice"] == "force_continue"
        assert res["preflight_fatal_failure"] is True
        assert res["preflight_max_attempts_reached"] is True
