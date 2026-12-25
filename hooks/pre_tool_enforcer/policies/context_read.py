# pre_tool_enforcer/policies/context_read.py
# INACTIVE. Written to block Write/Edit/NotebookEdit/Bash until context was read.
# Windows-safe: ASCII only, no Unicode characters.
"""INACTIVE: this check enforces nothing.

Its hook (pre-tool-enforcer.py) is not registered (ADR-006), and it waits for a
.context-read-*.json flag that no code in this repository writes.
"""

import json
import os
from pathlib import Path

from ..loaders import get_current_session_id

BLOCKED_IF_NO_CONTEXT = {"Write", "Edit", "NotebookEdit", "Bash"}


def check_context_read_complete(tool_name, tool_input):
    """Inactive check: would block a write before SRS, README, CLAUDE.md were read.

    It acts only on a .context-read-SESSION-PID.json flag, which nothing writes,
    and its hook is not registered. Reading before coding is advice.

    Args:
        tool_name (str): Name of the tool being invoked.
        tool_input (dict): Tool parameters (unused by this check).

    Returns:
        tuple: (blocked: bool, message: str)
    """
    if tool_name not in BLOCKED_IF_NO_CONTEXT:
        return False, ""

    current_session_id = get_current_session_id()
    if not current_session_id:
        return False, ""

    try:
        flag_dir = Path.home() / ".claude" / "memory" / "flags"
        pid = os.getpid()
        flag_pattern = ".context-read-" + current_session_id + "-" + str(pid) + ".json"

        flag_files = list(flag_dir.glob(flag_pattern)) if flag_dir.exists() else []
        if not flag_files:
            # Flag doesn't exist yet - fail-open (context-reader runs on UserPromptSubmit)
            return False, ""

        flag_file = flag_files[0]
        flag_data = json.loads(flag_file.read_text(encoding="utf-8"))

        is_new_project = flag_data.get("is_new_project", True)
        enforcement_applies = flag_data.get("enforcement_applies", False)

        if is_new_project:
            # Fresh project - no context files to read, skip enforcement
            return False, ""

        if not enforcement_applies:
            # Existing project but context was read
            return False, ""

        # Existing project AND enforcement applies - check flow-trace
        try:
            trace_path = Path.home() / ".claude" / "logs" / "flow-trace.json"
            if trace_path.exists():
                trace_data = json.loads(trace_path.read_text(encoding="utf-8"))
                pipeline = trace_data.get("pipeline", [])
                for entry in pipeline:
                    if entry.get("step") == "LEVEL_1_CONTEXT":
                        return False, ""
            # Context not read - block
            return True, ("Context not yet read for this session. " "Wait for Level 1 sync to complete before writing.")
        except Exception:
            pass  # fail-open on parse errors

    except Exception:
        pass  # fail-open on any error

    return False, ""
