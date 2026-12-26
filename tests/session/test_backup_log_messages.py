"""The backup log lines show real values under loguru and the stdlib logger."""

import io
import logging
from pathlib import Path
from typing import Iterator

import pytest
from loguru import logger as loguru_logger

from sdlc_engine.session import backup_manager

_STEP = "step"


@pytest.fixture(params=["loguru", "stdlib"])
def log_text(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> Iterator[io.StringIO]:
    """Point the module at one of the two loggers and capture what it writes.

    Args:
        request: Carries the logger under test.
        monkeypatch: Restores the module logger afterwards.

    Yields:
        io.StringIO: One ``LEVEL function message`` line per record.
    """
    out = io.StringIO()
    if request.param == "loguru":
        monkeypatch.setattr(backup_manager, "logger", loguru_logger)
        sink = loguru_logger.add(out, level="DEBUG", format="{level} {function} {message}")
        yield out
        loguru_logger.remove(sink)
    else:
        fallback = logging.getLogger("test_backup_log_messages")
        handler = logging.StreamHandler(out)
        handler.setFormatter(logging.Formatter("%(levelname)s %(funcName)s %(message)s"))
        fallback.addHandler(handler)
        fallback.setLevel(logging.DEBUG)
        monkeypatch.setattr(backup_manager, "logger", fallback)
        yield out
        fallback.removeHandler(handler)


def test_backup_diff_and_restore_lines_name_the_paths(log_text: io.StringIO, tmp_path: Path) -> None:
    """A backup, diff and restore cycle logs the paths and no placeholder.

    Args:
        log_text: Captured log.
        tmp_path: Temporary directory.
    """
    target = tmp_path / "app{0}.py"
    target.write_bytes(b"x = 1\n")
    manager = backup_manager.BackupManager("log_lines", backup_base_dir=str(tmp_path / "logs"))

    assert manager.backup_file(str(target), _STEP)
    target.write_bytes(b"x = 2\n")
    diff = manager.generate_diff(str(target), _STEP, "fix")
    assert diff
    assert manager.restore_file(str(target), _STEP)

    copy = next(manager.backup_dir.glob("step_*.py"))
    text = log_text.getvalue()
    assert f"INFO backup_file Backup created successfully: {target} -> {copy}" in text
    assert f"INFO generate_diff Diff generated successfully: {diff}" in text
    assert f"INFO restore_file Restored: {target} from {copy.resolve()}" in text
    assert "%s" not in text


def test_failure_lines_keep_braces_from_the_error(log_text: io.StringIO, tmp_path: Path) -> None:
    """A warning and an error with braces in the text are logged, not raised.

    Args:
        log_text: Captured log.
        tmp_path: Temporary directory.
    """
    broken = tmp_path / "broken.py"
    broken.write_bytes(b"x = {\n")
    manager = backup_manager.BackupManager("log_errors", backup_base_dir=str(tmp_path / "logs"))

    assert manager.backup_file(str(tmp_path / "missing.py"), _STEP) is False
    assert manager.validate_file_integrity(str(broken), _STEP) is False

    text = log_text.getvalue()
    assert f"WARNING backup_file File not found for backup: {tmp_path / 'missing.py'}" in text
    assert f"ERROR validate_file_integrity Syntax error detected in {broken}: '{{' was never closed" in text
    assert "%s" not in text
