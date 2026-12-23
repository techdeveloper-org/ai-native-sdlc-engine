"""Shared project-scan traversal for the Level 0 Pre-Flight Sanity Guard.

Single implementation of the vendor-directory prune list and the capped project
file walk. Before this module existed the list and the generator were copied
verbatim in ``preflight_nodes`` and ``encoding_scan``; a fix to one never reached
the other.

The walk is deliberately unchanged in behaviour from the copies it replaces:
the same nineteen vendor directory names are pruned in place, ``*.egg-info``
suffixes are pruned, and every yielded path is resolved and confirmed to sit
inside the project root.
"""

import logging
import os
from pathlib import Path
from typing import FrozenSet, Iterator

_logger = logging.getLogger(__name__)

DEFAULT_SCAN_CAP: int = 500

PATH_SCAN_CAP: int = 5000
"""Ceiling for the Windows path check, which fails rather than truncate silently."""
"""Maximum number of files a single scan pass will yield.

The cap is a bounded-work guarantee for the T = 0 pre-flight stage, not a
performance tuning knob. It matches the bound documented in section 2.3 of the
Encoding Validation policy so both scans share one limit.
"""

VENDOR_DIR_NAMES: FrozenSet[str] = frozenset(
    {
        ".venv",
        "venv",
        "env",
        "node_modules",
        "site-packages",
        ".git",
        "__pycache__",
        "dist",
        "build",
        ".tox",
        ".mypy_cache",
        ".pytest_cache",
        ".eggs",
        "sessions",
        ".sdlc",
        ".claude",
        ".gemini",
        ".ruff_cache",
        ".hypothesis",
    }
)
"""Directories that are never descended into during a project scan."""


def iter_project_py_files(
    project_root: Path,
    cap: int = DEFAULT_SCAN_CAP,
) -> Iterator[Path]:
    """Yield up to ``cap`` project-owned Python files under ``project_root``.

    Vendor directories are pruned by mutating ``dirnames`` in place during the
    walk, so pruned subtrees are never descended into at all. Each candidate is
    resolved once and compared against the resolved root, so a symlink pointing
    outside the project is skipped rather than scanned or fixed.

    Directory iteration order is sorted so repeated scans of an unchanged tree
    yield the same sequence. Without this, two scans of the same project could
    report the same violations in a different order, which makes any comparison
    between passes unreliable.

    Args:
        project_root: Root directory to walk.
        cap: Maximum number of files to yield.

    Yields:
        Path: A resolved-contained ``.py`` path under ``project_root``.

    Raises:
        None: An unreadable or unresolvable candidate is skipped and logged at
            DEBUG; the walk continues.
    """
    count = 0
    try:
        resolved_root = project_root.resolve()
    except (OSError, RuntimeError) as exc:
        _logger.debug("scan_utils: cannot resolve project root %s: %s", project_root, exc)
        return

    for root, dirnames, filenames in os.walk(project_root):
        dirnames[:] = sorted(d for d in dirnames if d not in VENDOR_DIR_NAMES and not d.endswith(".egg-info"))
        for filename in sorted(filenames):
            if not filename.lower().endswith(".py"):
                continue
            if count >= cap:
                return
            candidate = Path(root) / filename
            try:
                if not candidate.resolve().is_relative_to(resolved_root):
                    continue
            except (OSError, ValueError, RuntimeError) as exc:
                _logger.debug("scan_utils: skipping unresolvable candidate %s: %s", candidate, exc)
                continue
            yield candidate
            count += 1


def is_within(root: Path, candidate: Path) -> bool:
    """Report whether ``candidate`` resolves to a location inside ``root``.

    This is the containment predicate used wherever a path derived from mutable
    state is about to be read or written. It resolves both sides first, so a
    ``..`` segment, an absolute path outside the root, and a symlink pointing
    outside the root are all refused.

    Args:
        root: Directory the candidate must stay inside.
        candidate: Path to test.

    Returns:
        bool: True when the resolved candidate is inside the resolved root.
    """
    try:
        return candidate.resolve().is_relative_to(root.resolve())
    except (OSError, ValueError, RuntimeError):
        return False
