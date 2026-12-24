"""Read-only run mode, used by the ``plan`` command.

A read-only run analyses the project and assembles a plan. It creates no issue,
ticket, branch or commit and writes nothing into the project directory. Runtime
data (session logs, flow trace, checkpoints) still goes to the user's home.

Windows-safe: ASCII only.
"""

import os

READ_ONLY_ENV = "SDLC_READ_ONLY"

READ_ONLY_COMMAND = "plan"


def apply_run_mode(command: str) -> None:
    """Set the process environment for the declared pipeline command.

    For ``plan`` this forces dry-run, so Step 2 onwards do nothing, and hook
    mode, so the implementation and pull request steps are not in the graph.
    Any other command clears a read-only marker inherited from a parent shell.

    Args:
        command: Value declared with ``--invoked-by=``.
    """
    if command != READ_ONLY_COMMAND:
        os.environ.pop(READ_ONLY_ENV, None)
        return
    for name in (READ_ONLY_ENV, "SDLC_DRY_RUN", "CLAUDE_DRY_RUN", "SDLC_HOOK_MODE", "CLAUDE_HOOK_MODE"):
        os.environ[name] = "1"


def is_read_only() -> bool:
    """Report whether this run must leave the project untouched.

    Returns:
        bool: True during a ``plan`` run.
    """
    return os.environ.get(READ_ONLY_ENV) == "1"
