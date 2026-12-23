"""Tests that the Level 0 fixer never writes outside the project root."""

import os

import pytest

from sdlc_engine.security.preflight_recovery import _resolve_in_root, fix_preflight_guard_issues


@pytest.fixture
def project(tmp_path):
    """Return a project root with one file inside and one outside."""
    root = tmp_path / "project"
    root.mkdir()
    (root / "inside.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "outside.py").write_bytes(b"\xef\xbb\xbfx = 1\n")
    return root


def test_outside_targets_are_refused_loudly(project):
    """Absolute and parent-relative escapes are reported."""
    errors = []
    assert _resolve_in_root(str(project.parent / "outside.py"), project, errors) is None
    assert _resolve_in_root("../outside.py", project, errors) is None
    assert len(errors) == 2


def test_inside_allowed_missing_silent_directory_refused(project):
    """Only an existing regular file is writable."""
    errors = []
    assert _resolve_in_root("inside.py", project, errors) == project / "inside.py"
    assert _resolve_in_root("gone.py", project, errors) is None
    assert errors == []
    assert _resolve_in_root(".", project, errors) is None
    assert errors


def test_file_symlink_is_refused(project):
    """An in-root link must not be replaced."""
    try:
        os.symlink(project / "inside.py", project / "link.py")
    except OSError:
        pytest.skip("symlinks require privileges on this platform")
    errors = []
    assert _resolve_in_root("link.py", project, errors) is None
    assert errors


def test_fixer_leaves_outside_file_untouched(project):
    """A poisoned state entry cannot modify a file outside the root."""
    outside = project.parent / "outside.py"
    before = outside.read_bytes()
    result = fix_preflight_guard_issues(
        {
            "project_root": str(project),
            "unicode_check": True,
            "encoding_check": False,
            "encoding_bom_files": [str(outside)],
            "encoding_disruptive_files": [],
            "encoding_non_utf8_files": [],
            "windows_path_check": True,
        }
    )
    assert outside.read_bytes() == before
    assert any("Refused" in message for message in result["preflight_fix_errors"])
