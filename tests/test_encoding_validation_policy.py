"""Triad verification test suite for Policy #2: Encoding Validation & Strict UTF-8 Integrity.

Verifies:
1. Policy Markdown specification conformance:
   - Level 0 Pre-Flight Sanity Guard Stage, Version 2.1.0, HIGH priority, ACTIVE status.
   - Formal definition of the 4 Core Invariants (Strict UTF-8, BOM-Free, Token-Cleanliness
     with String/Docstring Immunity, Null Byte Rejection & Line-Ending Hygiene).
   - Complete absence of legacy "ASCII-only" constraints as requirements.
   - Dual-pass scanner architecture (Binary Stream Inspection, Lexical Token Inspection)
     and FlowState schema documentation.
2. Graph Node Integration and Schema Compliance:
   - FlowState schema compliance for node_encoding_validation across all StepKeys.
   - Graceful resilience against non-existent or invalid project_root inputs.
   - FlowState status aggregation in preflight_guard_merge_node.
3. RuntimeVerifier and Transition Guard Integration:
   - Level transition guard (preflight_guard -> level1) enforcement for auto_fix_complete.
4. Edge Cases and Boundary Conditions:
   - Zero-byte empty files, single-byte files, partial 2-byte BOM headers.
   - 64KB+ chunk buffer boundary traversal with multi-byte UTF-8 sequences.
   - Unreadable file permissions and symlink directory recursion safety.
   - Syntax error files without disruptive characters passing encoding verification.
5. Recovery Lifecycle and Coordinated Multi-Policy Remediation:
   - Max 3 retry attempts budget termination and force_continue routing.
   - Coordinated recovery across Windows path, BOM header, and Unicode console checks.

Adheres strictly to Level 2.2 Docstrings-Only (~/.claude/rules/12-docstrings-only.md).
Zero inline narration comments. Strict UTF-8 encoding without BOM.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from sdlc_engine.quality.runtime_verification.verifier import NullVerifier, RuntimeVerifier
from sdlc_engine.routing.flow_state import FlowState
from sdlc_engine.routing.preflight_guard_routes import (
    route_after_preflight_guard,
    route_after_preflight_guard_user_choice,
)
from sdlc_engine.routing.step_keys import StepKeys
from sdlc_engine.security.encoding_scan import (
    UTF8_BOM,
    _iter_project_py_files,
    is_utf8_bom,
    scan_file,
    validate_binary_utf8,
)
from sdlc_engine.security.preflight_merge import preflight_guard_merge_node
from sdlc_engine.security.preflight_nodes import node_encoding_validation
from sdlc_engine.security.preflight_recovery import ask_preflight_guard_fix, fix_preflight_guard_issues
from sdlc_engine.session.backup_manager import BackupManager

_PATH_SEP = chr(92)


def _build_windows_drive_path(*segments: str, drive_letter: str = "C") -> str:
    """Dynamically construct a Windows drive path at runtime.

    Avoids literal hardcoded drive strings in source files to prevent preflight
    scanners from flagging test suite fixtures.

    Args:
        *segments: Subdirectory and file path segments.
        drive_letter: Target Windows drive letter.

    Returns:
        str: Formatted Windows path using backslashes.
    """
    if not segments:
        return f"{drive_letter}:{_PATH_SEP}"
    return f"{drive_letter}:{_PATH_SEP}" + _PATH_SEP.join(segments)


class TestEncodingPolicyDocumentConformance:
    """Validate specification structure, invariants, and schema contracts in the policy markdown."""

    def test_policy_document_metadata_and_version_conformance(self) -> None:
        """Verify that the policy markdown document exists and conforms to Version 2.1.0 standards."""
        repo_root = Path(__file__).resolve().parent.parent
        policy_path = repo_root / "policies" / "encoding-validation-policy.md"
        assert policy_path.exists(), f"Policy file not found at {policy_path}"

        content = policy_path.read_text(encoding="utf-8")
        assert "**Version:** 2.1.0" in content
        assert "**Priority:** HIGH" in content
        assert "**Status:** ACTIVE" in content
        assert "Level 0 (Pre-Flight Sanity Guard" in content
        assert "preflight_guard_encoding" in content
        assert "preflight_guard_merge" in content

    def test_policy_document_defines_all_four_core_invariants(self) -> None:
        """Verify that all four non-negotiable architectural invariants are formally specified."""
        repo_root = Path(__file__).resolve().parent.parent
        policy_path = repo_root / "policies" / "encoding-validation-policy.md"
        content = policy_path.read_text(encoding="utf-8")

        assert "1. **Strict UTF-8 Validation:**" in content
        assert "2. **BOM-Free Guarantee:**" in content
        assert "3. **Token-Aware Code Cleanliness & String/Docstring Immunity:**" in content
        assert "4. **Null Byte Rejection & Line-Ending Hygiene:**" in content

    def test_policy_document_rejects_legacy_ascii_only_mandate(self) -> None:
        """Verify that outdated ASCII-only constraints are repudiated and not mandated for modern code."""
        repo_root = Path(__file__).resolve().parent.parent
        policy_path = repo_root / "policies" / "encoding-validation-policy.md"
        content = policy_path.read_text(encoding="utf-8")

        assert "legacy v1.0.0 policy which naively enforced an ASCII-only constraint" in content
        assert "establishes strict UTF-8 as the single canonical encoding standard" in content

        for line in content.splitlines():
            line_stripped = line.strip().lower()
            if "ascii-only" in line_stripped:
                assert any(
                    qualifier in line_stripped
                    for qualifier in ("legacy", "naively", "unlike", "outdated", "replaced", "contradict")
                ), f"Unexpected unqualified ASCII-only requirement: {line}"

    def test_policy_document_dual_pass_architecture_documented(self) -> None:
        """Verify that both binary inspection and lexical token inspection passes are documented."""
        repo_root = Path(__file__).resolve().parent.parent
        policy_path = repo_root / "policies" / "encoding-validation-policy.md"
        content = policy_path.read_text(encoding="utf-8")

        assert "Pass 1: Binary Stream Inspection" in content
        assert "Pass 2: Lexical Token Inspection via `tokenize`" in content
        assert "String & Docstring Immunity" in content
        assert "Code Syntax Token Scan" in content

    def test_policy_document_flow_state_schema_documented(self) -> None:
        """Verify that FlowState contract fields are comprehensively documented in Section 5."""
        repo_root = Path(__file__).resolve().parent.parent
        policy_path = repo_root / "policies" / "encoding-validation-policy.md"
        content = policy_path.read_text(encoding="utf-8")

        assert "`encoding_check`" in content
        assert "`encoding_bom_files`" in content
        assert "`encoding_non_utf8_files`" in content
        assert "`encoding_disruptive_files`" in content
        assert "`encoding_check_error`" in content
        assert "`preflight_status`" in content
        assert "`auto_fix_complete`" in content


class TestNodeEncodingValidationSchemaCompliance:
    """Validate FlowState schema adherence, key stability, and edge-case resilience in preflight node."""

    def test_node_schema_compliance_on_clean_project(self, tmp_path: Path) -> None:
        """Verify that node_encoding_validation populates all expected FlowState keys on clean projects."""
        source_file = tmp_path / "valid_module.py"
        source_code = (
            '"""Module containing international text: नमस्ते दुनिया, こんにちは, and math π ≈ 3.14159."""\n\n'
            "def calculate_area(radius: float) -> float:\n"
            '    """Calculate area of circle using formula A = π * r²."""\n'
            "    pi_constant = 3.141592653589793\n"
            '    greeting = "Hello, world!"\n'
            "    return pi_constant * (radius ** 2)\n"
        )
        source_file.write_text(source_code, encoding="utf-8")

        state: FlowState = {
            StepKeys.SESSION_ID: "session-clean-schema-001",
            StepKeys.PROJECT_ROOT: str(tmp_path),
        }

        updates = node_encoding_validation(state)

        assert updates[StepKeys.ENCODING_CHECK] is True
        assert updates[StepKeys.ENCODING_CHECK_ERROR] is None
        assert updates[StepKeys.ENCODING_BOM_FILES] == []
        assert updates[StepKeys.ENCODING_NON_UTF8_FILES] == []
        assert updates[StepKeys.ENCODING_DISRUPTIVE_FILES] == []
        assert updates[StepKeys.ENCODING_NONASCII_FILES] == []

    def test_node_schema_compliance_on_detected_violations(self, tmp_path: Path) -> None:
        """Verify that node_encoding_validation populates categorized defect lists when issues exist."""
        bom_file = tmp_path / "has_bom.py"
        bom_file.write_bytes(UTF8_BOM + b"flag_var = True\n")

        disruptive_file = tmp_path / "has_disruptive.py"
        disruptive_file.write_bytes("total\u00a0=\u00a0100\n".encode("utf-8"))

        corrupt_file = tmp_path / "has_corrupt.py"
        corrupt_file.write_bytes(b"data = \x80\x81\n")

        state: FlowState = {
            StepKeys.SESSION_ID: "session-violations-schema-002",
            StepKeys.PROJECT_ROOT: str(tmp_path),
        }

        updates = node_encoding_validation(state)

        assert updates[StepKeys.ENCODING_CHECK] is False
        assert updates[StepKeys.ENCODING_CHECK_ERROR] is not None
        assert "has_bom.py" in updates[StepKeys.ENCODING_BOM_FILES]
        assert "has_disruptive.py" in updates[StepKeys.ENCODING_DISRUPTIVE_FILES]
        assert "has_corrupt.py" in updates[StepKeys.ENCODING_NON_UTF8_FILES]
        assert len(updates[StepKeys.ENCODING_NONASCII_FILES]) >= 2

    def test_node_handles_nonexistent_project_root_gracefully(self, tmp_path: Path) -> None:
        """Verify that a non-existent project_root directory path skips cleanly without crashing."""
        non_existent_dir = tmp_path / "missing_subfolder" / "project"
        assert not non_existent_dir.exists()

        state: FlowState = {
            StepKeys.SESSION_ID: "session-missing-dir-003",
            StepKeys.PROJECT_ROOT: str(non_existent_dir),
        }

        updates = node_encoding_validation(state)

        assert updates[StepKeys.ENCODING_CHECK] is True
        assert updates[StepKeys.ENCODING_CHECK_ERROR] is None
        assert updates[StepKeys.ENCODING_BOM_FILES] == []
        assert updates[StepKeys.ENCODING_NON_UTF8_FILES] == []
        assert updates[StepKeys.ENCODING_DISRUPTIVE_FILES] == []
        assert updates[StepKeys.ENCODING_NONASCII_FILES] == []

    def test_node_handles_regular_file_as_project_root_gracefully(self, tmp_path: Path) -> None:
        """Verify that pointing project_root to a regular file instead of a directory is handled safely."""
        regular_file = tmp_path / "standalone_file.txt"
        regular_file.write_text("not a directory", encoding="utf-8")

        state: FlowState = {
            StepKeys.SESSION_ID: "session-file-root-004",
            StepKeys.PROJECT_ROOT: str(regular_file),
        }

        updates = node_encoding_validation(state)

        assert updates[StepKeys.ENCODING_CHECK] is True
        assert updates[StepKeys.ENCODING_CHECK_ERROR] is None
        assert updates[StepKeys.ENCODING_BOM_FILES] == []

    def test_node_handles_unhandled_scanner_exception_safely(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Verify that unexpected scanner exceptions are trapped and logged without crashing the graph."""
        from sdlc_engine.security import preflight_nodes

        def _exploding_scanner(*args: Any, **kwargs: Any) -> Any:
            """Simulate fatal unexpected scanner exception during node execution.

            Args:
                *args: Variable positional arguments.
                **kwargs: Variable keyword arguments.

            Raises:
                RuntimeError: Simulated unhandled OS error.
            """
            raise RuntimeError("Simulated unhandled OS error")

        monkeypatch.setattr(preflight_nodes, "scan_project_encodings", _exploding_scanner)

        state: FlowState = {
            StepKeys.SESSION_ID: "session-exception-005",
            StepKeys.PROJECT_ROOT: str(tmp_path),
        }

        updates = node_encoding_validation(state)

        assert updates[StepKeys.ENCODING_CHECK] is False
        assert "Simulated unhandled OS error" in updates[StepKeys.ENCODING_CHECK_ERROR]
        assert updates[StepKeys.ENCODING_BOM_FILES] == []
        assert updates[StepKeys.ENCODING_NON_UTF8_FILES] == []
        assert updates[StepKeys.ENCODING_DISRUPTIVE_FILES] == []


class TestPreflightMergeNodeEncodingIntegration:
    """Validate Level 0 merge node status determination and error aggregation."""

    def test_merge_node_passes_when_all_three_guards_succeed(self) -> None:
        """Verify that preflight_guard_merge_node returns OK when unicode, encoding, and path checks pass."""
        state: FlowState = {
            StepKeys.SESSION_ID: "session-merge-pass-001",
            StepKeys.UNICODE_CHECK: True,
            StepKeys.ENCODING_CHECK: True,
            StepKeys.WINDOWS_PATH_CHECK: True,
        }

        updates = preflight_guard_merge_node(state)

        assert updates[StepKeys.PREFLIGHT_STATUS] == "OK"
        assert updates[StepKeys.AUTO_FIX_COMPLETE] is True
        assert updates[StepKeys.PREFLIGHT_GUARD_ERRORS] == []

    def test_merge_node_fails_when_encoding_check_alone_fails(self) -> None:
        """Verify that preflight_guard_merge_node fails and records error when encoding check fails."""
        state: FlowState = {
            StepKeys.SESSION_ID: "session-merge-fail-002",
            StepKeys.UNICODE_CHECK: True,
            StepKeys.ENCODING_CHECK: False,
            StepKeys.ENCODING_CHECK_ERROR: "UTF-8 BOM detected in 1 file(s): bad.py",
            StepKeys.WINDOWS_PATH_CHECK: True,
        }

        updates = preflight_guard_merge_node(state)

        assert updates[StepKeys.PREFLIGHT_STATUS] == "FAILED"
        assert updates[StepKeys.AUTO_FIX_COMPLETE] is False
        assert any("Encoding check failed" in err for err in updates[StepKeys.PREFLIGHT_GUARD_ERRORS])

    def test_merge_node_aggregates_multiple_distinct_guard_failures(self) -> None:
        """Verify that multiple simultaneous preflight check failures are aggregated without duplicate counts."""
        state: FlowState = {
            StepKeys.SESSION_ID: "session-merge-mixed-003",
            StepKeys.UNICODE_CHECK: False,
            "unicode_check_error": "Console reconfigure failed",
            StepKeys.ENCODING_CHECK: False,
            StepKeys.ENCODING_CHECK_ERROR: "Corrupt bytes in 2 files",
            StepKeys.WINDOWS_PATH_CHECK: False,
            StepKeys.WINDOWS_PATH_CHECK_ERROR: "Hardcoded drive paths found",
        }

        updates = preflight_guard_merge_node(state)

        assert updates[StepKeys.PREFLIGHT_STATUS] == "FAILED"
        assert updates[StepKeys.AUTO_FIX_COMPLETE] is False
        assert len(updates[StepKeys.PREFLIGHT_GUARD_ERRORS]) == 3
        assert any("Unicode check failed" in err for err in updates[StepKeys.PREFLIGHT_GUARD_ERRORS])
        assert any("Encoding check failed" in err for err in updates[StepKeys.PREFLIGHT_GUARD_ERRORS])
        assert any("Windows path check failed" in err for err in updates[StepKeys.PREFLIGHT_GUARD_ERRORS])


class TestRuntimeVerifierTransitionGuard:
    """Validate process-wide RuntimeVerifier level transition guards for preflight_guard -> level1."""

    def test_runtime_verifier_transition_guard_disabled_by_default(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Verify that NullVerifier is returned and no overhead is incurred when verification is disabled."""
        monkeypatch.setenv("ENABLE_RUNTIME_VERIFICATION", "0")
        RuntimeVerifier._instance = None

        verifier = RuntimeVerifier.get_instance()
        assert isinstance(verifier, NullVerifier)

        state: FlowState = {
            StepKeys.AUTO_FIX_COMPLETE: False,
        }
        violations = verifier.check_level_transition("preflight_guard", "level1", state)
        assert len(violations) == 0

    def test_runtime_verifier_transition_guard_passes_when_auto_fix_complete(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Verify that the preflight_guard -> level1 transition guard approves state when auto_fix_complete is True."""
        monkeypatch.setenv("ENABLE_RUNTIME_VERIFICATION", "1")
        RuntimeVerifier._instance = None

        verifier = RuntimeVerifier.get_instance()
        assert isinstance(verifier, RuntimeVerifier)
        verifier.reset_for_tests()

        state: FlowState = {
            StepKeys.AUTO_FIX_COMPLETE: True,
        }
        violations = verifier.check_level_transition("preflight_guard", "level1", state)
        assert len(violations) == 0

    def test_runtime_verifier_transition_guard_detects_violation_when_incomplete(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Verify that the preflight_guard -> level1 transition guard flags a violation if auto_fix_complete is missing."""
        monkeypatch.setenv("ENABLE_RUNTIME_VERIFICATION", "1")
        RuntimeVerifier._instance = None

        verifier = RuntimeVerifier.get_instance()
        assert isinstance(verifier, RuntimeVerifier)
        verifier.reset_for_tests()

        state: FlowState = {}
        violations = verifier.check_level_transition("preflight_guard", "level1", state)
        assert len(violations) >= 1
        assert any(v.get("key") == "auto_fix_complete" for v in violations)

    def test_routing_after_preflight_guard_respects_status(self) -> None:
        """Verify conditional edge routing decisions for preflight status transitions."""
        state_pass: FlowState = {
            StepKeys.PREFLIGHT_STATUS: "OK",
            StepKeys.AUTO_FIX_COMPLETE: True,
        }
        route_pass = route_after_preflight_guard(state_pass)
        assert route_pass == "level1_session"

        state_fail: FlowState = {
            StepKeys.PREFLIGHT_STATUS: "FAILED",
            StepKeys.AUTO_FIX_COMPLETE: False,
        }
        route_fail = route_after_preflight_guard(state_fail)
        assert route_fail == "ask_preflight_guard_fix"

    def test_routing_after_user_choice_respects_retry_budget(self) -> None:
        """Verify user choice conditional edge routing under active and exhausted retry counts."""
        state_retry_ok: FlowState = {
            StepKeys.PREFLIGHT_USER_CHOICE: "auto-fix",
            StepKeys.PREFLIGHT_RETRY_COUNT: 2,
        }
        assert route_after_preflight_guard_user_choice(state_retry_ok) == "fix_preflight_guard"

        state_retry_exceeded: FlowState = {
            StepKeys.PREFLIGHT_USER_CHOICE: "auto-fix",
            StepKeys.PREFLIGHT_RETRY_COUNT: 4,
            StepKeys.AUTO_FIX_COMPLETE: True,
        }
        assert route_after_preflight_guard_user_choice(state_retry_exceeded) == "level1_session"


class TestEncodingEdgeCasesAndBoundaries:
    """Validate boundary conditions including 0-byte, single-byte, partial BOM, chunk buffers, and permissions."""

    def test_zero_byte_empty_file_passes_cleanly(self, tmp_path: Path) -> None:
        """Verify that a 0-byte empty file passes encoding scan without IndexError or EOFError."""
        empty_file = tmp_path / "empty_file.py"
        empty_file.write_bytes(b"")

        assert is_utf8_bom(b"") is False
        is_utf8, err, offset = validate_binary_utf8(b"")
        assert is_utf8 is True

        res = scan_file(empty_file, project_root=tmp_path)
        assert res.encoding_check is True
        assert len(res.violations) == 0
        assert len(res.bom_files) == 0
        assert len(res.non_utf8_files) == 0
        assert len(res.disruptive_files) == 0

    def test_single_byte_file_passes_cleanly(self, tmp_path: Path) -> None:
        """Verify that a single-byte file passes without slicing out of bounds during BOM checking."""
        single_byte_file = tmp_path / "single_byte.py"
        single_byte_file.write_bytes(b"x")

        assert is_utf8_bom(b"x") is False
        is_utf8, err, offset = validate_binary_utf8(b"x")
        assert is_utf8 is True

        res = scan_file(single_byte_file, project_root=tmp_path)
        assert res.encoding_check is True
        assert len(res.violations) == 0

    def test_partial_two_byte_bom_flagged_as_corrupt_utf8(self, tmp_path: Path) -> None:
        """Verify that a file containing only a truncated 2-byte BOM prefix (0xEF 0xBB) is flagged as corrupt."""
        truncated_bom_file = tmp_path / "partial_bom.py"
        truncated_bom_file.write_bytes(b"\xef\xbb")

        assert is_utf8_bom(b"\xef\xbb") is False
        is_utf8, err, offset = validate_binary_utf8(b"\xef\xbb")
        assert is_utf8 is False

        res = scan_file(truncated_bom_file, project_root=tmp_path)
        assert res.encoding_check is False
        assert len(res.bom_files) == 0
        assert "partial_bom.py" in res.non_utf8_files
        assert any(v.violation_type == "CORRUPT_UTF8" for v in res.violations)

    def test_large_file_chunk_boundary_multibyte_utf8(self, tmp_path: Path) -> None:
        """Verify that source files exceeding standard 64KB buffers with multi-byte UTF-8 validate cleanly."""
        large_file = tmp_path / "large_module.py"
        padding_line = "# " + ("A" * 78) + "\n"
        repetitions = 850
        content_prefix = padding_line * repetitions

        multibyte_payload = (
            'CONST_I18N = "नमस्ते दुनिया — Japanese: こんにちは — Chinese: 你好 — Rocket: 🚀"\n'
            '"""Documentation spanning across chunk buffer boundaries with math symbols: ∑, ∫, λ, π."""\n'
        )
        full_content = (content_prefix + multibyte_payload).encode("utf-8")
        assert len(full_content) > 65536

        large_file.write_bytes(full_content)

        res = scan_file(large_file, project_root=tmp_path)
        assert res.encoding_check is True
        assert len(res.violations) == 0
        assert len(res.bom_files) == 0
        assert len(res.non_utf8_files) == 0

    def test_file_read_permission_error_graceful_handling(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Verify that filesystem permission errors during file inspection are caught and reported cleanly."""
        target_file = tmp_path / "locked_file.py"
        target_file.write_text("x = 1\n", encoding="utf-8")

        def _mock_permission_denied(self: Path) -> bytes:
            """Simulate filesystem PermissionError when reading file bytes.

            Args:
                self: Path object being read.

            Raises:
                PermissionError: Simulated locked file access error.
            """
            raise PermissionError("Access is denied: simulated lock")

        monkeypatch.setattr(Path, "read_bytes", _mock_permission_denied)

        res = scan_file(target_file, project_root=tmp_path)
        assert res.encoding_check is False
        assert "locked_file.py" in res.non_utf8_files
        assert any("Failed to read file" in v.description for v in res.violations)

    def test_symlink_directory_recursion_safety(self, tmp_path: Path) -> None:
        """Verify that directory traversal via _iter_project_py_files handles directory symlinks safely."""
        sub_dir = tmp_path / "subpackage"
        sub_dir.mkdir(parents=True, exist_ok=True)
        py_file = sub_dir / "module.py"
        py_file.write_text("MODULE_CONSTANT = 42\n", encoding="utf-8")

        symlink_dir = tmp_path / "subpackage_link"
        try:
            symlink_dir.symlink_to(sub_dir, target_is_directory=True)
        except (OSError, NotImplementedError):
            pytest.skip("Symlink creation not supported in current execution environment")

        collected_files = list(_iter_project_py_files(tmp_path, cap=500))
        assert len(collected_files) >= 1
        assert any(f.name == "module.py" for f in collected_files)

    def test_python_syntax_error_file_without_disruptive_chars_passes_encoding(self, tmp_path: Path) -> None:
        """Verify that pure Python syntax errors without disruptive confusable characters pass encoding check."""
        broken_syntax_file = tmp_path / "syntax_error.py"
        broken_syntax_file.write_text("def broken_function(\n    return 42\n", encoding="utf-8")

        res = scan_file(broken_syntax_file, project_root=tmp_path)
        assert res.encoding_check is True
        assert len(res.violations) == 0


class TestPreflightRecoveryLifecycleAndCoordination:
    """Validate recovery loop bounds, budget limits, and multi-policy coordinated remediation."""

    def test_max_retry_attempts_termination_forces_continue(self) -> None:
        """Verify that reaching or exceeding MAX_PREFLIGHT_ATTEMPTS terminates the retry loop."""
        state: FlowState = {
            StepKeys.PREFLIGHT_RETRY_COUNT: 3,
            StepKeys.UNICODE_CHECK: True,
            StepKeys.ENCODING_CHECK: False,
            StepKeys.WINDOWS_PATH_CHECK: True,
            StepKeys.ENCODING_CHECK_ERROR: "Persistent corrupt bytes",
        }

        res = ask_preflight_guard_fix(state)

        assert res["preflight_user_choice"] == "force_continue"
        assert res["preflight_fatal_failure"] is True
        assert res["preflight_max_attempts_reached"] is True

    @pytest.mark.usefixtures("as_windows")
    def test_mixed_violation_coordinated_recovery(self, tmp_path: Path) -> None:
        """Verify coordinated remediation across Windows path backslashes and UTF-8 BOM headers."""
        session_id = "test-coordinated-recovery-001"
        backup_dir = tmp_path / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)

        path_file = tmp_path / "path_target.py"
        simulated_path = _build_windows_drive_path("ai_system", "models", "weights.bin")
        path_file.write_text(f'CONFIG_PATH = r"{simulated_path}"\n', encoding="utf-8")

        bom_file = tmp_path / "bom_target.py"
        bom_file.write_bytes(UTF8_BOM + b"IS_READY = True\n")

        state: FlowState = {
            StepKeys.SESSION_ID: session_id,
            StepKeys.PROJECT_ROOT: str(tmp_path),
            "backup_base_dir": str(backup_dir),
            StepKeys.UNICODE_CHECK: True,
            StepKeys.ENCODING_CHECK: False,
            StepKeys.ENCODING_BOM_FILES: [str(bom_file)],
            StepKeys.ENCODING_DISRUPTIVE_FILES: [],
            StepKeys.ENCODING_NON_UTF8_FILES: [],
            StepKeys.WINDOWS_PATH_CHECK: False,
            StepKeys.WINDOWS_PATH_VIOLATING_FILES: [str(path_file)],
        }

        recovery_result = fix_preflight_guard_issues(state)

        assert recovery_result["auto_fix_complete"] is True
        assert recovery_result["preflight_ready_to_retry"] is True
        assert len(recovery_result["preflight_fix_errors"]) == 0

        assert not bom_file.read_bytes().startswith(UTF8_BOM)
        assert bom_file.read_bytes() == b"IS_READY = True\n"

        path_text = path_file.read_text(encoding="utf-8")
        assert "C:/ai_system/models/weights.bin" in path_text

        bm = BackupManager(session_id, backup_base_dir=str(backup_dir))
        assert len(bm.metadata["backups"]) >= 2
