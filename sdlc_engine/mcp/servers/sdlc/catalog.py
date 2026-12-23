"""Find the user's skills and agents, wherever they keep them."""

import json
import os
import re
from pathlib import Path

_DESCRIPTION = re.compile(r"^description:[ \t]*(.*(?:\n[ \t]+\S.*)*)", re.M)
_CONFIG_FILE = Path(".sdlc") / "config.json"


def search_paths(kind: str, project_root: Path) -> list:
    """List the directories searched for one kind of definition.

    ``SDLC_SKILL_PATHS`` / ``SDLC_AGENT_PATHS`` or the ``skill_paths`` /
    ``agent_paths`` keys of ``~/.sdlc/config.json`` replace the defaults, which
    are the folders Claude Code itself reads.

    Args:
        kind: ``skill`` or ``agent``.
        project_root: Project directory.

    Returns:
        list: Directories, configured ones first.
    """
    configured = os.environ.get(f"SDLC_{kind.upper()}_PATHS", "").split(os.pathsep)
    configured = [entry for entry in configured if entry.strip() and not entry.startswith("${")]
    if not configured:
        try:
            config = json.loads((Path.home() / _CONFIG_FILE).read_text(encoding="utf-8"))
            configured = list(config.get(f"{kind}_paths") or [])
        except (OSError, ValueError, AttributeError):
            configured = []
    if configured:
        return [Path(entry).expanduser() for entry in configured]
    return [project_root / ".claude" / f"{kind}s", Path.home() / ".claude" / f"{kind}s"]


def _definitions(kind: str, directory: Path):
    """Yield the definition files under one directory.

    Args:
        kind: ``skill`` or ``agent``.
        directory: Directory to search.

    Yields:
        tuple: Name and file.
    """
    for path in sorted(directory.rglob("*.md")):
        lower = path.name.lower()
        if kind == "skill":
            if lower == "skill.md":
                yield path.parent.name, path
        elif lower == "agent.md":
            yield path.parent.name, path
        elif path.parent == directory and lower != "readme.md":
            yield path.stem, path


def _description(path: Path) -> str:
    """Read the frontmatter description.

    Args:
        path: Definition file.

    Returns:
        str: Description on one line, or an empty string.
    """
    try:
        with path.open(encoding="utf-8", errors="replace") as handle:
            head = handle.read(4000)
    except OSError:
        return ""
    found = _DESCRIPTION.search(head)
    return " ".join(found.group(1).split()).lstrip(">|- ").strip("\"'") if found else ""


def find(kind: str, project_root: Path, query: str, limit: int) -> dict:
    """Rank definitions by how many query words they mention.

    Args:
        kind: ``skill`` or ``agent``.
        project_root: Project directory.
        query: Words to look for; empty lists by name.
        limit: Most entries returned.

    Returns:
        dict: Directories searched, total found and the best matches.
    """
    words = [word for word in re.findall(r"[a-z0-9+#]+", query.lower()) if len(word) > 1]
    paths = search_paths(kind, project_root)
    seen, matches = set(), []
    for directory in paths:
        if not directory.is_dir():
            continue
        for name, path in _definitions(kind, directory):
            if name in seen:
                continue
            seen.add(name)
            description = _description(path)
            text = f"{name} {description}".lower()
            score = sum(2 if word in name.lower() else 1 for word in words if word in text)
            if score or not words:
                matches.append((-score, name, description[:200], str(path)))
    return {
        "searched": [str(path) for path in paths],
        "total": len(seen),
        "matches": [{"name": n, "description": d, "file": f} for _, n, d, f in sorted(matches)[:limit]],
    }
