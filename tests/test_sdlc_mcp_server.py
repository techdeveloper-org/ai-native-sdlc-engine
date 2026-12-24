"""The LLM-free tools served to a Claude Code session (#373)."""

import json
from pathlib import Path

import pytest

from sdlc_engine.mcp.servers.sdlc import catalog, server

ROOT = Path(__file__).resolve().parents[1]
BOM = b"\xef\xbb\xbf"


@pytest.fixture
def home(tmp_path: Path, monkeypatch) -> Path:
    """Give the test its own home folder.

    Args:
        tmp_path: Temporary directory.
        monkeypatch: Pytest patcher.

    Returns:
        Path: The home folder.
    """
    folder = tmp_path / "home"
    folder.mkdir()
    monkeypatch.setattr(Path, "home", staticmethod(lambda: folder))
    for name in ("SDLC_SKILL_PATHS", "SDLC_AGENT_PATHS"):
        monkeypatch.delenv(name, raising=False)
    return folder


def test_check_changes_nothing_and_fix_repairs(tmp_path: Path, home: Path) -> None:
    """check_project reports the problem and fix_project removes it.

    Args:
        tmp_path: Temporary directory.
        home: Isolated home folder.
    """
    project = tmp_path / "project"
    project.mkdir()
    target = project / "n.py"
    target.write_bytes(BOM + b"y = 2\n")

    report = server.check_project(str(project))
    assert report["encoding"]["ok"] is False
    assert target.read_bytes().startswith(BOM)

    result = server.fix_project(str(project))
    assert result["after"]["encoding"]["ok"] is True
    assert target.read_bytes() == b"y = 2\n"
    assert result["backup_session"].startswith("mcp-")


@pytest.mark.parametrize("bad", ["missing", "home", "root"])
def test_unsafe_project_directory_is_refused(tmp_path: Path, home: Path, bad: str) -> None:
    """A missing folder, the home folder and a drive root are never rewritten.

    Args:
        tmp_path: Temporary directory.
        home: Isolated home folder.
        bad: Which unsafe folder to pass.
    """
    target = {"missing": tmp_path / "nope", "home": home, "root": Path(tmp_path.anchor)}[bad]
    with pytest.raises(ValueError):
        server.fix_project(str(target))


def test_skills_come_from_project_then_configured_folders(tmp_path: Path, home: Path) -> None:
    """Claude's own folders are the default and the config file replaces them.

    Args:
        tmp_path: Temporary directory.
        home: Isolated home folder.
    """
    own = tmp_path / ".claude" / "skills" / "pytest-helper"
    own.mkdir(parents=True)
    (own / "SKILL.md").write_text("---\ndescription: Python testing tips\n---\n", encoding="utf-8")
    found = catalog.find("skill", tmp_path, "testing", 5)
    assert [match["name"] for match in found["matches"]] == ["pytest-helper"]

    other = tmp_path / "library" / "rust-core"
    other.mkdir(parents=True)
    (other / "SKILL.md").write_text("---\ndescription: Rust testing\n---\n", encoding="utf-8")
    (home / ".sdlc").mkdir()
    config = {"skill_paths": [str(tmp_path / "library")]}
    (home / ".sdlc" / "config.json").write_text(json.dumps(config), encoding="utf-8")
    found = catalog.find("skill", tmp_path, "testing", 5)
    assert [match["name"] for match in found["matches"]] == ["rust-core"]


def test_plugin_points_at_a_published_entry_point_of_this_version() -> None:
    """The plugin must launch a script this package declares, at this version."""
    plugin = ROOT / "plugins" / "sdlc-tools"
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    args = json.loads((plugin / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]["sdlc"]["args"]
    assert args[1].endswith(f"@v{version}")
    assert f'{args[2]} = "sdlc_engine.mcp.servers.sdlc.server:main"' in (ROOT / "pyproject.toml").read_text(
        encoding="utf-8"
    )
    manifest = json.loads((plugin / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert manifest["version"] == version
    assert f"{args[1]} python -c pass" in (plugin / "README.md").read_text(encoding="utf-8")


def test_check_project_returns_warnings_of_a_passing_check(tmp_path):
    """The calling session sees warnings, not only the server's stderr."""
    project = tmp_path / "warned"
    project.mkdir()
    (project / "m.py").write_text('P = "{}:/{}"\n'.format("C", "data"), encoding="utf-8")
    entry = server.check_project(str(project))["windows_path"]
    assert entry["ok"] is True
    assert entry["warnings"] == ["Forward-slash drive path: m.py:1"]
    assert entry["warning_count"] == 1
