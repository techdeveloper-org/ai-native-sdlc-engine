# -*- coding: utf-8 -*-
"""
preference_tracker.py - Level 1 history count of skill, agent and task-type words

Counts how many recent sessions mention each known skill name, agent name and
task-type word, and keeps those found in at least MIN_OCCURRENCES sessions. The
result is informational: the pipeline records it and nothing applies it.
Negation is not understood, so "do not refactor" counts as a refactor mention.

Policy Reference: policies/user-preferences-policy.md

Usage (from the engine root):
    python -m sdlc_engine.context.architecture.preference_tracker
    python -m sdlc_engine.context.architecture.preference_tracker <sessions_dir>
    python -m sdlc_engine.context.architecture.preference_tracker --json
    python -m sdlc_engine.context.architecture.preference_tracker --update
    python -m sdlc_engine.context.architecture.preference_tracker --show-stored
"""

import argparse
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from sdlc_engine.shared.config.claude_paths import display_path

# ============================================================================
# CONSTANTS
# ============================================================================

# Minimum number of appearances across sessions to register as a preference
MIN_OCCURRENCES = 3

# Bounds on how much session history one run may read.
#
# This function used to read EVERY .md/.txt/.json/.log file under every session
# directory, fully into memory, with no bound of any kind. A stack sampler run on
# 2026-08-09 measured 106 of a 184-second pipeline run inside _read_file. The
# directory it walks is ~/.claude/memory/logs/sessions, which on the machine that
# found this held 4.4 GB across 1,658 session directories -- 11,050 matching text
# files, read in full, on every run. The cost grows with every run the engine
# performs, because each run writes another session directory that the next run
# then reads, and it had already pushed one run past the entry point's
# 300-second orchestration cap.
#
# What the reading is FOR sets the bound. track_preferences lowercases the text and
# asks whether known skill and agent names appear in it, then keeps anything seen
# in at least MIN_OCCURRENCES sessions. That is a frequency heuristic over recent
# behaviour: the hundred-and-fifty-first megabyte of a single log cannot change a
# preference that three separate sessions did not already establish, and a session
# from six months ago is not evidence about what the user prefers now.
MAX_SESSIONS_SCANNED = 25
MAX_FILE_BYTES = 1_000_000

# Result keys that hold ranked {name, count, score} lists
_RANKED_KEYS = ("preferred_skills", "preferred_agents", "common_task_types")

# Output file for storing learned preferences
PREFERENCES_FILE = Path.home() / ".claude" / "memory" / "user-preferences.json"

# Known skill names to search for in session text
KNOWN_SKILLS = [
    "python-core",
    "python-design-patterns-core",
    "clean-architecture",
    "error-handling-patterns",
    "logging-patterns",
    "performance-optimization",
    "rdbms-core",
    "nosql-core",
    "redis-core",
    "message-queues-core",
    "api-design-core",
    "graphql-core",
    "authentication-core",
    "testing-core",
    "json-core",
    "system-design",
    "langgraph-core",
    "langchain-core",
    "fastmcp-core",
    "react-core",
    "angular-core",
    "swiftui-core",
    "docker",
    "kubernetes",
    "jenkins-pipeline",
]

# Known agent names to search for in session text
KNOWN_AGENTS = [
    "python-backend-engineer",
    "spring-boot-microservices",
    "ui-ux-designer",
    "angular-engineer",
    "swiftui-designer",
    "devops-engineer",
    "qa-testing-agent",
    "python-system-scripting",
    "data-engineer",
    "ml-engineer",
]

# Task type keywords (maps keyword -> task type label)
TASK_TYPE_KEYWORDS = {
    "bug fix": "bug_fix",
    "bugfix": "bug_fix",
    "fix": "bug_fix",
    "feature": "feature",
    "new feature": "feature",
    "implement": "feature",
    "refactor": "refactor",
    "refactoring": "refactor",
    "test": "testing",
    "tests": "testing",
    "unit test": "testing",
    "documentation": "documentation",
    "docs": "documentation",
    "performance": "performance",
    "optimization": "performance",
    "security": "security",
    "deployment": "devops",
    "ci/cd": "devops",
    "docker": "devops",
    "kubernetes": "devops",
    "data migration": "data",
    "migration": "data",
    "api": "api_development",
    "rest api": "api_development",
    "graphql": "api_development",
}


# ============================================================================
# CORE FUNCTION
# ============================================================================


def track_preferences(
    sessions_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Count known skill, agent and task-type words in recent sessions.

    A session is one subdirectory of sessions_dir with all its text files, or one
    text file lying directly in sessions_dir. A name is counted once per session,
    and only as a whole word, so "latest" is not a mention of "test".

    Args:
        sessions_dir: Directory containing session files (or session subdirectories).
                      Defaults to the pipeline's sessions root.

    Returns:
        A dict with keys:
            - preferred_skills (list): Skills ranked by frequency [{name, count, score}].
            - preferred_agents (list): Agents ranked by frequency [{name, count, score}].
            - common_task_types (list): Task types ranked by frequency [{name, count, score}].
            - sessions_analysed (int): Number of sessions read.
            - sessions_dir (str): Directory analysed.
            - timestamp (str): ISO timestamp.
            - learning_threshold (int): Min occurrences to register as preference.
    """
    if sessions_dir is None:
        sessions_dir = _default_sessions_dir()

    sessions_dir = Path(sessions_dir)

    # Collect all text content from session files
    session_texts = _collect_session_texts(sessions_dir)
    session_count = len(session_texts)

    # Count occurrences across all sessions
    skill_counts: Counter = Counter()
    agent_counts: Counter = Counter()
    task_counts: Counter = Counter()

    for text in session_texts:
        text_lower = text.lower()

        # Skills
        for skill in KNOWN_SKILLS:
            if _mentions(text_lower, skill):
                skill_counts[skill] += 1

        # Agents
        for agent in KNOWN_AGENTS:
            if _mentions(text_lower, agent):
                agent_counts[agent] += 1

        # Task types
        seen_task_types_this_session: set = set()
        for keyword, task_type in TASK_TYPE_KEYWORDS.items():
            if _mentions(text_lower, keyword):
                seen_task_types_this_session.add(task_type)
        for task_type in seen_task_types_this_session:
            task_counts[task_type] += 1

    # Build ranked preference lists (filter by minimum occurrences)
    preferred_skills = _build_ranked_list(skill_counts, session_count)
    preferred_agents = _build_ranked_list(agent_counts, session_count)
    common_task_types = _build_ranked_list(task_counts, session_count)

    return {
        "preferred_skills": preferred_skills,
        "preferred_agents": preferred_agents,
        "common_task_types": common_task_types,
        "sessions_analysed": session_count,
        "sessions_dir": str(sessions_dir),
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "learning_threshold": MIN_OCCURRENCES,
    }


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================


def _default_sessions_dir() -> Path:
    """Return the sessions root the pipeline and the hooks write to."""
    from sdlc_engine.context.helpers import _get_sessions_root

    return _get_sessions_root()


def _mentions(text_lower: str, term: str) -> bool:
    """Tell whether term occurs in text_lower as a whole word.

    The substring test and the literal-first pattern keep the scan fast: a
    pattern that opens with a lookbehind is tried at every character, which
    took about 4 seconds per megabyte of session text. The lookbehind therefore
    follows the term and re-reads it to inspect the character before the match.

    Args:
        text_lower: Lowercased session text.
        term: Skill name, agent name or task keyword.

    Returns:
        True when no letter, digit or underscore touches either end of a match.
    """
    needle = term.lower()
    if needle not in text_lower:
        return False
    literal = re.escape(needle)
    return re.search(literal + r"(?<!\w" + literal + r")(?!\w)", text_lower) is not None


def _newest(paths: List[Path]) -> List[Path]:
    """Return at most MAX_SESSIONS_SCANNED paths, newest first by mtime.

    mtime is used rather than the name because session directory names are
    UUID-bearing and do not sort chronologically.
    """
    try:
        paths = sorted(paths, key=lambda p: p.stat().st_mtime, reverse=True)
    except OSError:
        pass
    return paths[:MAX_SESSIONS_SCANNED]


def _collect_session_texts(sessions_dir: Path) -> List[str]:
    """Collect one text per session found under sessions_dir.

    The files of a session subdirectory are joined into a single text. A file
    lying directly in sessions_dir is a session of its own. Subdirectories and
    loose files are each capped at the newest MAX_SESSIONS_SCANNED.
    """
    texts: List[str] = []
    if not sessions_dir.exists():
        return texts

    text_extensions = {".md", ".txt", ".json", ".log"}
    truncated_files = 0

    def _read_file(path: Path) -> Optional[str]:
        """Read at most MAX_FILE_BYTES of one file."""
        nonlocal truncated_files
        try:
            with path.open("r", encoding="utf-8", errors="replace") as handle:
                content = handle.read(MAX_FILE_BYTES)
        except OSError:
            return None
        if len(content) == MAX_FILE_BYTES:
            truncated_files += 1
        return content

    try:
        entries = list(sessions_dir.iterdir())
    except OSError:
        return texts

    loose_files = [e for e in entries if e.is_file() and e.suffix.lower() in text_extensions]
    session_dirs = [e for e in entries if e.is_dir()]
    kept_files = _newest(loose_files)
    kept_dirs = _newest(session_dirs)
    skipped_sessions = len(loose_files) - len(kept_files) + len(session_dirs) - len(kept_dirs)

    for item in kept_files:
        content = _read_file(item)
        if content:
            texts.append(content)

    for session_dir in kept_dirs:
        try:
            subitems = list(session_dir.iterdir())
        except OSError:
            continue
        contents = [_read_file(s) for s in subitems if s.is_file() and s.suffix.lower() in text_extensions]
        joined = "\n".join(c for c in contents if c)
        if joined:
            texts.append(joined)

    # A cap that hides its own size turns a sampled result into one that reads as
    # complete. Reported on stderr rather than through a logger because this module
    # is loaded by path as a standalone script and has no logger of its own.
    if skipped_sessions or truncated_files:
        print(
            "[preference_tracker] sampled history: skipped %d older session(s), "
            "truncated %d file(s) at %d characters" % (skipped_sessions, truncated_files, MAX_FILE_BYTES),
            file=sys.stderr,
        )

    return texts


def _build_ranked_list(
    counts: Counter,
    total_sessions: int,
) -> List[Dict[str, Any]]:
    """Build a ranked list of preferences from a Counter.

    Filters out items with fewer than MIN_OCCURRENCES appearances.
    Adds a confidence score (fraction of sessions that mentioned the item).

    Args:
        counts: Counter of {name: occurrence_count}.
        total_sessions: Total number of sessions analysed.

    Returns:
        List of {name, count, score} dicts sorted by count descending.
    """
    ranked = []
    for name, count in counts.most_common():
        if count < MIN_OCCURRENCES:
            break
        score = round(count / max(total_sessions, 1), 3)
        ranked.append({"name": name, "count": count, "score": score})
    return ranked


# ============================================================================
# PERSISTENCE
# ============================================================================


def load_stored_preferences(
    preferences_file: Optional[Path] = None,
) -> Dict[str, Any]:
    """Load previously stored preferences from disk.

    Keys the file lacks are filled from the empty structure, and list entries
    without a name, count and score are left out, so a hand-written or older
    file can still be reported.

    Args:
        preferences_file: Path to the JSON preferences file.
                          Defaults to ~/.claude/memory/user-preferences.json.

    Returns:
        Dict with stored preferences, or the empty structure if the file does not
        exist, is not readable JSON or does not hold an object.
    """
    if preferences_file is None:
        preferences_file = PREFERENCES_FILE

    preferences_file = Path(preferences_file)
    if not preferences_file.exists():
        return _empty_preferences()

    try:
        data = json.loads(preferences_file.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return _empty_preferences()
    if not isinstance(data, dict):
        return _empty_preferences()
    prefs = {**_empty_preferences(), **data}
    for key in _RANKED_KEYS:
        items = prefs[key] if isinstance(prefs[key], list) else []
        prefs[key] = [item for item in items if _is_ranked_entry(item)]
    return prefs


def _is_ranked_entry(item: Any) -> bool:
    """Tell whether a stored list entry has the shape the report prints.

    Args:
        item: One entry of a stored ranked list.

    Returns:
        True for a dict with a text name, a whole-number count and a score from
        0 to 1.
    """
    return (
        isinstance(item, dict)
        and isinstance(item.get("name"), str)
        and isinstance(item.get("count"), int)
        and isinstance(item.get("score"), (int, float))
        and 0 <= item["score"] <= 1
    )


def save_preferences(
    prefs: Dict[str, Any],
    preferences_file: Optional[Path] = None,
) -> bool:
    """Save preferences to disk.

    Args:
        prefs: Preference dict from track_preferences().
        preferences_file: Destination path.
                          Defaults to ~/.claude/memory/user-preferences.json.

    Returns:
        True on success, False on error.
    """
    if preferences_file is None:
        preferences_file = PREFERENCES_FILE

    preferences_file = Path(preferences_file)
    try:
        preferences_file.parent.mkdir(parents=True, exist_ok=True)
        preferences_file.write_text(
            json.dumps(prefs, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        return True
    except OSError:
        return False


def _empty_preferences() -> Dict[str, Any]:
    """Return an empty preferences structure."""
    return {
        "preferred_skills": [],
        "preferred_agents": [],
        "common_task_types": [],
        "sessions_analysed": 0,
        "sessions_dir": "",
        "timestamp": "",
        "learning_threshold": MIN_OCCURRENCES,
    }


# ============================================================================
# CLI ENTRY POINT
# ============================================================================


def _print_human(prefs: Dict[str, Any]) -> None:
    """Print a human-readable preferences report."""
    print("\nUser Preference Report")
    print("=" * 50)
    print(f"  Sessions dir:      {prefs['sessions_dir']}")
    print(f"  Sessions analysed: {prefs['sessions_analysed']}")
    print(f"  Timestamp:         {prefs['timestamp']}")
    print(f"  Min occurrences:   {prefs['learning_threshold']}\n")

    def _print_category(label: str, items: List[Dict[str, Any]]) -> None:
        print(f"  [{label}]")
        if not items:
            print("    (none above threshold)")
        else:
            for item in items:
                bar_len = int(item["score"] * 10)
                bar = "#" * bar_len + "." * (10 - bar_len)
                print(f"    {item['name']:<35} " f"[{bar}] {item['score'] * 100:.0f}%  " f"({item['count']} sessions)")
        print()

    _print_category("PREFERRED SKILLS", prefs["preferred_skills"])
    _print_category("PREFERRED AGENTS", prefs["preferred_agents"])
    _print_category("COMMON TASK TYPES", prefs["common_task_types"])


def main() -> int:
    """CLI entry point for preference_tracker.py."""
    parser = argparse.ArgumentParser(description="Count skill, agent and task-type words in session history.")
    parser.add_argument(
        "sessions_dir",
        nargs="?",
        default=None,
        help="Sessions directory to analyse (default: the pipeline's sessions root)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output result as JSON",
    )
    parser.add_argument(
        "--update",
        action="store_true",
        help="Replace the stored file with this scan: {}".format(display_path("memory", "user-preferences.json")),
    )
    parser.add_argument(
        "--show-stored",
        action="store_true",
        help="Show currently stored preferences without re-analysing sessions",
    )
    args = parser.parse_args()

    if args.show_stored:
        stored = load_stored_preferences()
        if args.json:
            print(json.dumps(stored, indent=2))
        else:
            _print_human(stored)
        return 0

    sessions_dir = Path(args.sessions_dir) if args.sessions_dir else None
    prefs = track_preferences(sessions_dir)

    if args.update:
        if not save_preferences(prefs):
            print("ERROR: Failed to save preferences.", file=sys.stderr)
            return 1
        print(f"Preferences saved to {PREFERENCES_FILE}")

    if args.json:
        print(json.dumps(prefs, indent=2))
    else:
        _print_human(prefs)

    return 0


if __name__ == "__main__":
    sys.exit(main())
