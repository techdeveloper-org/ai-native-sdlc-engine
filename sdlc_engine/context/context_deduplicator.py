"""
Context Deduplicator - Remove redundant information across loaded context files.

Targets duplicate content between SRS, README, and CLAUDE.md.
Deduplication is only applied when it saves > 20% of total context space.

Algorithm:
1. Tokenize each context string into sentences/lines
2. Build a fingerprint set (normalized line hashes) from the primary doc
3. Remove lines from secondary docs that already appear in an earlier one,
   leaving code blocks, headings (# or underlined), pipe table rows and
   short lines alone
4. Compute space savings: if >= 20%, return deduplicated dict, else return original

Usage:
    from context_deduplicator import deduplicate_context
    deduped = deduplicate_context(context_data)
"""

import hashlib
import re
from typing import Dict, List, Tuple

from sdlc_engine.shared.logging.logger_factory import get_logger

logger = get_logger(__name__)

# Only apply deduplication if it saves more than this fraction of total size
MIN_SAVINGS_RATIO = 0.20  # 20%

# Shorter lines are structure (list markers, labels, rules) and are never removed
MIN_DEDUP_LINE_CHARS = 16

# A backtick run with another backtick later on the line is inline code, not a fence
_FENCE = re.compile(r"`{3,}(?![^`]*`)|~{3,}")

# A fence may open on the first line of a list item, as in "1. ```bash"
_LIST_MARKERS = re.compile(r"(?:(?:[-*+]|\d{1,9}[.)])[ \t]+)*")

# A line under (or over) a heading: = or - of any length, or one other
# punctuation character repeated, as reStructuredText allows
_UNDERLINE = re.compile(r"[=-]+|([!-/:-@\[-`{-~])\1+")

# Priority order: higher priority docs define the "canonical" text
# Lines seen in earlier docs are removed from later docs
PRIORITY_ORDER = ["srs", "readme", "claude_md"]


# ============================================================================
# PUBLIC API
# ============================================================================


def deduplicate_context(contexts: dict) -> dict:
    """Find and remove duplicate information across context files.

    Checks for duplicate content across: SRS, README, CLAUDE.md.
    Only applies deduplication if it saves > 20% of total context space.

    Args:
        contexts: Dict with keys "srs", "readme", "claude_md" (str or None),
                  plus "files_loaded" list and any other metadata.

    Returns:
        Deduplicated context dict (same shape as input).
        If savings < 20%, returns a shallow copy of the original unchanged.
    """
    if not contexts or not isinstance(contexts, dict):
        return contexts

    # Extract text values from context
    texts: Dict[str, str] = {}
    for key in PRIORITY_ORDER:
        val = contexts.get(key)
        if val and isinstance(val, str) and val.strip():
            texts[key] = val

    if len(texts) < 2:
        # Nothing to deduplicate
        return dict(contexts)

    # Calculate original total size
    original_size = sum(len(t.encode("utf-8", errors="ignore")) for t in texts.values())
    if original_size == 0:
        return dict(contexts)

    deduped_texts, _ = _remove_repeats(texts)

    # Calculate savings ratio
    new_size = sum(len(t.encode("utf-8", errors="ignore")) for t in deduped_texts.values())
    savings_ratio = (original_size - new_size) / original_size if original_size > 0 else 0.0

    # Only apply deduplication if savings >= threshold
    if savings_ratio >= MIN_SAVINGS_RATIO:
        result = dict(contexts)
        for key, deduped_text in deduped_texts.items():
            result[key] = deduped_text
        result["_dedup_applied"] = True
        result["_dedup_savings_ratio"] = round(savings_ratio, 3)
        result["_dedup_original_bytes"] = original_size
        result["_dedup_new_bytes"] = new_size
        logger.info(
            "[CONTEXT DEDUP] Applied: {:.1f}% savings ({} -> {} bytes)",
            savings_ratio * 100,
            original_size,
            new_size,
        )
        return result
    else:
        # Savings below threshold - return original unchanged
        result = dict(contexts)
        result["_dedup_applied"] = False
        result["_dedup_savings_ratio"] = round(savings_ratio, 3)
        result["_dedup_original_bytes"] = original_size
        result["_dedup_new_bytes"] = new_size
        logger.debug(
            "[CONTEXT DEDUP] Skipped: {:.1f}% savings < {:.0f}% threshold",
            savings_ratio * 100,
            MIN_SAVINGS_RATIO * 100,
        )
        return result


# ============================================================================
# HELPERS
# ============================================================================


def _opening_fence(line: str) -> Tuple[str, int]:
    """Find the code fence a line opens, after any list markers.

    Args:
        line: One line of a document.

    Returns:
        (fence characters, column they start at), or ("", 0) when the line
        opens no fence.
    """
    stripped = line.strip()
    start = _LIST_MARKERS.match(stripped).end()
    opening = _FENCE.match(stripped, start)
    if not opening:
        return "", 0
    return opening.group(0), len(line) - len(line.lstrip()) + start


def _protected_lines(lines: List[str]) -> List[bool]:
    """Mark the lines deduplication must neither remove nor count as seen.

    Protected are fenced code blocks with their fences (also when the fence
    opens on a list item line), indented code, headings
    that start with # or are underlined, table rows that start with | and lines
    shorter than MIN_DEDUP_LINE_CHARS. An underlined heading covers the
    underline and every line above it up to a blank line or a fence, because
    Markdown lets such a heading wrap. A fence is closed only by a fence line
    indented at most three columns more than the one that opened it. A fence
    left open, as when the text was cut at a character cap, protects the rest
    of the text.

    Args:
        lines: Lines of one document.

    Returns:
        One flag per line, True when the line is protected.
    """
    flags: List[bool] = []
    fence = ""
    column = 0
    for line in lines:
        stripped = line.strip()
        if fence:
            flags.append(True)
            indent = len(line) - len(line.lstrip())
            if indent <= column + 3 and stripped.startswith(fence) and not stripped.strip(fence[0]):
                fence = ""
            continue
        underline = not stripped.startswith("```") and _UNDERLINE.fullmatch(stripped)
        if underline:
            above = len(flags) - 1
            while above >= 0 and lines[above].strip() and not _opening_fence(lines[above])[0]:
                flags[above] = True
                above -= 1
        fence, column = _opening_fence(line)
        if fence:
            flags.append(True)
            continue
        flags.append(
            bool(underline)
            or len(stripped) < MIN_DEDUP_LINE_CHARS
            or stripped.startswith(("#", "|"))
            or line.startswith(("    ", "\t"))
        )
    return flags


def _remove_repeats(texts: Dict[str, str]) -> Tuple[Dict[str, str], int]:
    """Drop from each document the lines an earlier one in PRIORITY_ORDER has.

    Repeats inside one document stay, as do protected lines.

    Args:
        texts: Document key to text.

    Returns:
        (document key to remaining text, bytes removed)
    """
    seen: set = set()
    kept: Dict[str, str] = {}
    removed = 0
    for key in PRIORITY_ORDER:
        if key not in texts:
            continue
        lines = texts[key].splitlines(keepends=True)
        own: set = set()
        remaining: List[str] = []
        for line, protected in zip(lines, _protected_lines(lines)):
            if not protected:
                fp = _fingerprint(line.strip().lower())
                if fp in seen:
                    removed += len(line.encode("utf-8", errors="ignore"))
                    continue
                own.add(fp)
            remaining.append(line)
        seen |= own
        kept[key] = "".join(remaining)
    return kept, removed


def _fingerprint(text: str) -> str:
    """Produce a stable fingerprint for a normalized line of text.

    Uses MD5 (fast, not security-sensitive - just dedup hashing).
    """
    return hashlib.md5(text.encode("utf-8", errors="ignore")).hexdigest()


def dedup_savings_estimate(contexts: dict) -> Tuple[float, int, int]:
    """Estimate deduplication savings without actually deduplicating.

    Returns:
        (savings_ratio, original_bytes, estimated_new_bytes)
    """
    if not contexts or not isinstance(contexts, dict):
        return 0.0, 0, 0

    texts = {}
    for key in PRIORITY_ORDER:
        val = contexts.get(key)
        if val and isinstance(val, str) and val.strip():
            texts[key] = val

    if len(texts) < 2:
        return 0.0, 0, 0

    original_size = sum(len(t.encode("utf-8", errors="ignore")) for t in texts.values())
    if original_size == 0:
        return 0.0, 0, 0

    _, removed = _remove_repeats(texts)

    new_size = original_size - removed
    ratio = removed / original_size if original_size > 0 else 0.0
    return round(ratio, 3), original_size, new_size
