"""
Path Resolver for AI-Native SDLC Engine.

Single source of truth for ALL path resolution across the project.
No file should ever hardcode absolute paths - everything goes through here.

Path Standard:
    All paths are resolved via environment variable overrides with
    cross-platform defaults using Path.home(). Never hardcode usernames.

    | Path Type     | Env Override            | Default (all OS)            |
    |---------------|-------------------------|-----------------------------|
    | Claude Home   | CLAUDE_HOME             | ~/.claude/                  |
    | Scripts       | CLAUDE_SCRIPTS_DIR      | {CLAUDE_HOME}/scripts/      |
    | Policies      | CLAUDE_POLICIES_DIR     | {CLAUDE_HOME}/policies/     |
    | Settings      | CLAUDE_SETTINGS_FILE    | {CLAUDE_HOME}/settings.json |
    | Data/Memory   | CLAUDE_WORKFLOW_ENGINE_DATA_DIR | {CLAUDE_HOME}/memory/       |
    | Logs Root     | CLAUDE_LOGS_DIR         | {CLAUDE_HOME}/logs/         |
    | Telemetry     | (auto)                  | {LOGS}/telemetry/           |
    | Level Logs    | (auto)                  | {LOGS}/level/               |
    | Cache         | (auto)                  | {LOGS}/cache/               |
    | Error Logs    | (auto)                  | {LOGS}/errors/              |
    | Flow Traces   | (auto)                  | {LOGS}/flow-traces/         |
    | Benchmarks    | (auto)                  | {LOGS}/benchmarks/          |
    | Tool Opt Log  | (auto)                  | {LOGS}/tool-optimization.jsonl |
    | Skills        | CLAUDE_SKILLS_DIR       | {CLAUDE_HOME}/skills/       |
    | Agents        | CLAUDE_AGENTS_DIR       | {CLAUDE_HOME}/agents/       |

Priority chain for data directory:
    0. CLAUDE_WORKFLOW_ENGINE_DATA_DIR environment variable (set by IDE launcher)
    1. ~/.claude/memory/ (present when Claude Memory System is installed)
    2. <framework home>/data/ (standalone mode)

Module-level singletons:
    path_resolver (PathResolver): Global shared instance.

Convenience functions (all delegate to path_resolver):
    get_sessions_dir() -> Path
    get_logs_dir() -> Path
    get_config_dir() -> Path
    get_data_dir(subdir=None) -> Path
    get_file(*parts) -> Path
    is_global_mode() -> bool
    is_local_mode() -> bool
    get_mode_info() -> dict
    get_scripts_dir() -> Path
    get_policies_dir() -> Path
    get_session_logs_dir() -> Path
    get_claude_home() -> Path
    get_claude_logs_dir() -> Path
    get_claude_memory_dir() -> Path
    get_claude_sessions_dir() -> Path
    display_path(*parts) -> str
    get_settings_file() -> Path
    get_telemetry_dir() -> Path
    get_level_logs_dir() -> Path
    get_cache_logs_dir() -> Path
    get_error_logs_dir() -> Path
    get_flow_traces_dir() -> Path
    get_benchmarks_dir() -> Path
    get_tool_opt_log() -> Path
    get_skills_dir() -> Path
    get_agents_dir() -> Path

Classes:
    PathResolver: Data directory resolver with three-tier priority fallback.
"""

import os
from pathlib import Path


def _env_path(var_name, default):
    """Get path from environment variable or use default.

    Args:
        var_name: Environment variable name.
        default: Default Path object if env var not set.

    Returns:
        Path object from env var or default.
    """
    val = os.environ.get(var_name)
    if val:
        return Path(val)
    return default


def _env_path_priority(var_names, default):
    """Get path from first matching environment variable, or use default.

    Args:
        var_names: List of environment variable names to evaluate in order.
        default: Default Path object if none of the env vars are set.

    Returns:
        Path: Path object from the first populated env var, or default.
    """
    for var in var_names:
        val = os.environ.get(var)
        if val:
            return Path(val)
    return default


class PathResolver:
    """Resolve data storage paths for AI-Native SDLC Engine with a three-tier priority chain.

    Single source of truth for ALL paths. No hardcoded absolute paths anywhere.
    Every path is resolved via env var override -> cross-platform default.

    Chooses the base data directory according to the following priority:
    0. CLAUDE_WORKFLOW_ENGINE_DATA_DIR env var (IDE launcher override)
    1. ~/.claude/memory/ if it exists (Claude Memory System installed)
    2. <framework home>/data/ (standalone mode; never the install directory)

    Attributes:
        project_root (Path): Absolute path to the project root (parent of src/).
        claude_home (Path): Claude home directory (~/.claude/ or CLAUDE_HOME).
        base_dir (Path): The resolved data root directory for this instance.
        mode (str): Operating mode string - 'IDE', 'GLOBAL', or 'LOCAL'.
        has_global_memory (bool): True when using the global memory directory.
    """

    def __init__(self):
        """Initialize PathResolver and resolve the operating mode and base_dir."""
        self.project_root = Path(__file__).resolve().parents[3]

        # ---- Framework Home (Universal: SDLC_HOME > CLAUDE_HOME > ~/.sdlc > ~/.claude) ----
        claude_default = Path.home() / ".claude"
        sdlc_default = Path.home() / ".sdlc"
        fallback_home = sdlc_default if (sdlc_default.exists() or not claude_default.exists()) else claude_default
        self.sdlc_home = _env_path_priority(["SDLC_HOME", "CLAUDE_HOME"], fallback_home)
        self.claude_home = self.sdlc_home
        self.engine_home = self.sdlc_home
        self.global_memory = self.sdlc_home / "memory"

        # ---- Logs root (overridable for monitoring repo) ----
        self.logs_root = _env_path_priority(["SDLC_LOGS_DIR", "CLAUDE_LOGS_DIR"], self.sdlc_home / "logs")

        # Priority 0: Environment variable (set by IDE)
        env_data_dir = (
            os.environ.get("SDLC_DATA_DIR")
            or os.environ.get("AI_NATIVE_SDLC_ENGINE_DATA_DIR")
            or os.environ.get("CLAUDE_WORKFLOW_ENGINE_DATA_DIR")
        )
        if env_data_dir:
            self.base_dir = Path(env_data_dir)
            self.mode = "IDE"
            self.has_global_memory = False
            self._ensure_local_structure()
        # Priority 1: Global ~/.claude/memory
        elif self.global_memory.exists():
            self.base_dir = self.global_memory
            self.mode = "GLOBAL"
            self.has_global_memory = True
        # Priority 2: Local ./data/
        else:
            self.base_dir = self.sdlc_home / "data"
            self.mode = "LOCAL"
            self.has_global_memory = False
            self._ensure_local_structure()

    def _ensure_local_structure(self):
        """Create the required local data directory structure under base_dir.

        Creates the following subdirectories (parents=True, exist_ok=True):
        sessions/, logs/, config/, anomalies/, forecasts/, performance/.

        Returns:
            None
        """
        dirs = [
            self.base_dir / "sessions",
            self.base_dir / "logs",
            self.base_dir / "config",
            self.base_dir / "anomalies",
            self.base_dir / "forecasts",
            self.base_dir / "performance",
        ]
        for d in dirs:
            d.mkdir(parents=True, exist_ok=True)

    # ---- Data directories ----

    def get_sessions_dir(self):
        """Get sessions directory."""
        return self.base_dir / "sessions"

    def get_logs_dir(self):
        """Get logs directory."""
        return self.base_dir / "logs"

    def get_session_logs_dir(self):
        """Get per-session logs directory (flow-trace.json, etc.).

        Under the logs root, or under the data directory when an IDE sets one.
        """
        root = self.base_dir / "logs" if self.mode == "IDE" else self.logs_root
        return root / "sessions"

    def get_config_dir(self):
        """Get config directory."""
        return self.base_dir / "config"

    def get_data_dir(self, subdir=None):
        """Get data directory (optionally with subdirectory)."""
        if subdir:
            return self.base_dir / subdir
        return self.base_dir

    def get_file(self, *parts):
        """Get file path within data directory."""
        return self.base_dir.joinpath(*parts)

    # ---- Log subdirectories (all under logs_root) ----

    def get_telemetry_dir(self):
        """Get telemetry directory for per-step JSONL files."""
        d = self.logs_root / "telemetry"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def get_level_logs_dir(self):
        """Get level logs directory for per-level execution logs."""
        d = self.logs_root / "level"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def get_cache_logs_dir(self):
        """Get cache directory for cache stats and data."""
        d = self.logs_root / "cache"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def get_error_logs_dir(self):
        """Get error logs directory."""
        d = self.logs_root / "errors"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def get_flow_traces_dir(self):
        """Get flow traces directory for pipeline execution traces."""
        d = self.logs_root / "flow-traces"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def get_benchmarks_dir(self):
        """Get benchmarks directory for performance data."""
        d = self.logs_root / "benchmarks"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def get_tool_opt_log(self):
        """Get tool optimization JSONL log file path."""
        self.logs_root.mkdir(parents=True, exist_ok=True)
        return self.logs_root / "tool-optimization.jsonl"

    def get_skills_dir(self):
        """Get skills directory.

        Override: SDLC_SKILLS_DIR or CLAUDE_SKILLS_DIR env var.
        Default: {SDLC_HOME}/skills/
        """
        return _env_path_priority(["SDLC_SKILLS_DIR", "CLAUDE_SKILLS_DIR"], self.sdlc_home / "skills")

    def get_agents_dir(self):
        """Get agents directory.

        Override: SDLC_AGENTS_DIR or CLAUDE_AGENTS_DIR env var.
        Default: {SDLC_HOME}/agents/
        """
        return _env_path_priority(["SDLC_AGENTS_DIR", "CLAUDE_AGENTS_DIR"], self.sdlc_home / "agents")

    # ---- Universal SDLC / Engine directories ----

    def get_sdlc_home(self):
        """Get the SDLC engine home directory (~/.sdlc/, ~/.claude/, or SDLC_HOME)."""
        return self.sdlc_home

    def get_engine_home(self):
        """Get the universal framework home directory."""
        return self.engine_home

    def get_sdlc_logs_dir(self):
        """Get the SDLC logs root directory."""
        return self.logs_root

    def get_sdlc_memory_dir(self):
        """Get the SDLC memory directory."""
        return self.sdlc_home / "memory"

    def get_sdlc_sessions_dir(self):
        """Get the SDLC sessions directory."""
        return self.sdlc_home / "sessions"

    # ---- Claude directories (Backward Compatibility) ----

    def get_claude_home(self):
        """Get Claude home directory (~/.claude/ or CLAUDE_HOME)."""
        return self.claude_home

    def get_claude_logs_dir(self):
        """Get the Claude logs root.

        This is the root the per-session log, backup, checkpoint and cache
        trees hang off. It is distinct from get_logs_dir(), which returns the
        DATA directory's logs subtree and follows the data-dir priority chain.

        Override: SDLC_LOGS_DIR or CLAUDE_LOGS_DIR env var.
        Default: {SDLC_HOME}/logs/
        """
        return self.logs_root

    def get_claude_memory_dir(self):
        """Get the Claude memory directory.

        Override: none (derived from SDLC_HOME).
        Default: {SDLC_HOME}/memory/
        """
        return self.claude_home / "memory"

    def get_claude_sessions_dir(self):
        """Get the Claude sessions directory.

        Override: none (derived from SDLC_HOME).
        Default: {SDLC_HOME}/sessions/
        """
        return self.claude_home / "sessions"

    def display_path(self, *parts):
        """Render a path under the engine home in its portable display spelling.

        Help text, printed diagnostics, generated documentation and diagram
        captions need to NAME an engine home path without CONSTRUCTING one. They
        are still executable string literals, so spelling the path inline makes
        them drift the day the layout moves, but interpolating a resolved
        absolute path would embed one machine's home directory into messages and
        into generated files that are published.

        This returns the tilde-rooted spelling whenever the home sits at
        its default location under the user's home, and the absolute path only
        when SDLC_HOME or CLAUDE_HOME has been pointed somewhere else.

        Args:
            *parts: Path components to append below the home directory.

        Returns:
            str: Display path using forward slashes on every platform.
        """
        try:
            base = "~/" + self.sdlc_home.relative_to(Path.home()).as_posix()
        except ValueError:
            base = self.sdlc_home.as_posix()
        if not parts:
            return base
        tail = "/".join(str(part).strip("/") for part in parts if str(part).strip("/"))
        return base + "/" + tail if tail else base

    def get_scripts_dir(self):
        """Get scripts directory (hooks live here).

        Override: SDLC_SCRIPTS_DIR or CLAUDE_SCRIPTS_DIR env var.
        Default: {SDLC_HOME}/scripts/
        """
        return _env_path_priority(["SDLC_SCRIPTS_DIR", "CLAUDE_SCRIPTS_DIR"], self.sdlc_home / "scripts")

    def get_policies_dir(self):
        """Get policies directory.

        Override: SDLC_POLICIES_DIR or CLAUDE_POLICIES_DIR env var.
        Default: {SDLC_HOME}/policies/
        """
        return _env_path_priority(["SDLC_POLICIES_DIR", "CLAUDE_POLICIES_DIR"], self.sdlc_home / "policies")

    def get_settings_file(self):
        """Get settings.json file path.

        Override: SDLC_SETTINGS_FILE or CLAUDE_SETTINGS_FILE env var.
        Default: {SDLC_HOME}/settings.json
        """
        return _env_path_priority(["SDLC_SETTINGS_FILE", "CLAUDE_SETTINGS_FILE"], self.sdlc_home / "settings.json")

    # ---- Mode info ----

    def is_global_mode(self):
        """Check if using global ~/.claude/memory."""
        return self.mode == "GLOBAL"

    def is_local_mode(self):
        """Check if using local ./data/."""
        return self.mode == "LOCAL"

    def get_mode_info(self):
        """Get current mode information."""
        return {
            "mode": self.mode,
            "base_dir": str(self.base_dir),
            "claude_home": str(self.claude_home),
            "has_global_memory": self.has_global_memory,
        }


# Global instance
path_resolver = PathResolver()


# Convenience functions


def get_sessions_dir():
    """Return the sessions directory path from the global PathResolver instance.

    Returns:
        Path: Absolute path to the sessions directory.
    """
    return path_resolver.get_sessions_dir()


def get_logs_dir():
    """Return the logs directory path from the global PathResolver instance.

    Returns:
        Path: Absolute path to the logs directory.
    """
    return path_resolver.get_logs_dir()


def get_config_dir():
    """Return the config directory path from the global PathResolver instance.

    Returns:
        Path: Absolute path to the config directory.
    """
    return path_resolver.get_config_dir()


def get_data_dir(subdir=None):
    """Return the data root (optionally with a subdirectory appended).

    Args:
        subdir (str or None): Optional subdirectory name to append to the
            base data directory.

    Returns:
        Path: Absolute path to the data directory (or subdirectory).
    """
    return path_resolver.get_data_dir(subdir)


def get_file(*parts):
    """Return a file path constructed from the data root and the given parts.

    Args:
        *parts: Path components to join after the base data directory.

    Returns:
        Path: Absolute file path under the data directory.
    """
    return path_resolver.get_file(*parts)


def is_global_mode():
    """Return True when the global ~/.claude/memory directory is in use.

    Returns:
        bool: True if mode is 'GLOBAL', False otherwise.
    """
    return path_resolver.is_global_mode()


def is_local_mode():
    """Return True when the local ./data/ directory is in use.

    Returns:
        bool: True if mode is 'LOCAL', False otherwise.
    """
    return path_resolver.is_local_mode()


def get_mode_info():
    """Return a dictionary describing the current path resolver mode.

    Returns:
        dict: With keys:
            mode (str): 'IDE', 'GLOBAL', or 'LOCAL'.
            base_dir (str): String representation of the base directory.
            has_global_memory (bool): Whether global memory is available.
    """
    return path_resolver.get_mode_info()


def get_scripts_dir():
    """Return the scripts directory path from the global PathResolver instance.

    Returns:
        Path: Absolute path to ~/.claude/scripts/.
    """
    return path_resolver.get_scripts_dir()


def get_policies_dir():
    """Return the policies directory path from the global PathResolver instance.

    Returns:
        Path: Absolute path to ~/.claude/policies/.
    """
    return path_resolver.get_policies_dir()


def get_session_logs_dir():
    """Return the per-session logs directory path from the global PathResolver.

    Returns:
        Path: Absolute path to the session logs directory (logs/sessions/).
    """
    return path_resolver.get_session_logs_dir()


def get_claude_home():
    """Return the Claude home directory (~/.claude/ or CLAUDE_HOME).

    Returns:
        Path: Absolute path to the Claude home directory.
    """
    return path_resolver.get_claude_home()


def get_settings_file():
    """Return the settings.json file path.

    Returns:
        Path: Absolute path to settings.json.
    """
    return path_resolver.get_settings_file()


def get_claude_logs_dir():
    """Return the Claude logs root (CLAUDE_LOGS_DIR or {CLAUDE_HOME}/logs).

    Returns:
        Path: Absolute path to the Claude logs root.
    """
    return path_resolver.get_claude_logs_dir()


def get_claude_memory_dir():
    """Return the Claude memory directory ({CLAUDE_HOME}/memory).

    Returns:
        Path: Absolute path to the Claude memory directory.
    """
    return path_resolver.get_claude_memory_dir()


def get_claude_sessions_dir():
    """Return the Claude sessions directory ({CLAUDE_HOME}/sessions).

    Returns:
        Path: Absolute path to the Claude sessions directory.
    """
    return path_resolver.get_claude_sessions_dir()


def display_path(*parts):
    """Return the portable display spelling of a path under the Claude home.

    Args:
        *parts: Path components to append below the Claude home.

    Returns:
        str: Display path using forward slashes on every platform.
    """
    return path_resolver.display_path(*parts)


def get_telemetry_dir():
    """Return telemetry directory for per-step JSONL files."""
    return path_resolver.get_telemetry_dir()


def get_level_logs_dir():
    """Return level logs directory."""
    return path_resolver.get_level_logs_dir()


def get_cache_logs_dir():
    """Return cache logs directory."""
    return path_resolver.get_cache_logs_dir()


def get_error_logs_dir():
    """Return error logs directory."""
    return path_resolver.get_error_logs_dir()


def get_flow_traces_dir():
    """Return flow traces directory."""
    return path_resolver.get_flow_traces_dir()


def get_benchmarks_dir():
    """Return benchmarks directory."""
    return path_resolver.get_benchmarks_dir()


def get_tool_opt_log():
    """Return tool optimization JSONL log file path."""
    return path_resolver.get_tool_opt_log()


def get_skills_dir():
    """Return skills directory."""
    return path_resolver.get_skills_dir()


def get_agents_dir():
    """Return agents directory."""
    return path_resolver.get_agents_dir()


def get_sdlc_home():
    """Return the SDLC engine home directory.

    Returns:
        Path: Absolute path to the SDLC engine home directory.
    """
    return path_resolver.get_sdlc_home()


def get_engine_home():
    """Return the framework engine home directory.

    Returns:
        Path: Absolute path to the framework home directory.
    """
    return path_resolver.get_engine_home()


def get_sdlc_logs_dir():
    """Return the SDLC engine logs root directory.

    Returns:
        Path: Absolute path to the SDLC logs root.
    """
    return path_resolver.get_sdlc_logs_dir()


def get_sdlc_memory_dir():
    """Return the SDLC engine memory directory.

    Returns:
        Path: Absolute path to the SDLC memory directory.
    """
    return path_resolver.get_sdlc_memory_dir()


def get_sdlc_sessions_dir():
    """Return the SDLC engine sessions directory.

    Returns:
        Path: Absolute path to the SDLC sessions directory.
    """
    return path_resolver.get_sdlc_sessions_dir()
