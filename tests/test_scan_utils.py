"""Tests for the shared project walk and containment predicate."""

from sdlc_engine.security.scan_utils import is_within, iter_project_py_files


def test_walk_prunes_vendor_directories_and_sorts(tmp_path):
    """Vendor trees are never yielded and the order is stable."""
    for name in ("b.py", "a.py", "node_modules/x.py", "pkg.egg-info/y.py", "note.txt"):
        target = tmp_path / name
        target.parent.mkdir(exist_ok=True)
        target.write_text("", encoding="utf-8")
    assert [p.name for p in iter_project_py_files(tmp_path)] == ["a.py", "b.py"]


def test_walk_honours_cap(tmp_path):
    """No more than ``cap`` files are yielded."""
    for index in range(5):
        (tmp_path / f"f{index}.py").write_text("", encoding="utf-8")
    assert len(list(iter_project_py_files(tmp_path, cap=2))) == 2


def test_is_within_refuses_escape(tmp_path):
    """Parent segments cannot leave the root."""
    assert is_within(tmp_path, tmp_path / "a.py")
    assert not is_within(tmp_path, tmp_path / ".." / "a.py")
