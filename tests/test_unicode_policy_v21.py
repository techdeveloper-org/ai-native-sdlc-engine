"""Tests for the v2.1.0 Unicode policy behaviour of the node."""

from pathlib import Path

from sdlc_engine.security.preflight_nodes import node_unicode_fix


def test_text_findings_are_report_only(tmp_path):
    """A mixed-line-ending file is reported and the check still passes."""
    (tmp_path / "mixed.py").write_bytes(b"a = 1\r\nb = 2\n")
    result = node_unicode_fix({"project_root": str(tmp_path)})
    assert result["unicode_mixed_line_endings"] == ["mixed.py"]
    assert result["unicode_check"] is True


def test_policy_document_is_v21():
    """The policy text matches the implemented state contract."""
    text = (Path(__file__).resolve().parents[1] / "policies" / "unicode-fix-policy.md").read_text(encoding="utf-8")
    assert "**Version:** 2.1.0" in text
    assert "unicode_bidi_files" in text
