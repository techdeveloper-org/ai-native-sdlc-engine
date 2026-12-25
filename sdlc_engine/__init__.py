"""
SDLC Engine - AI-Native Orchestration Engine.

This package provides a StateGraph-based orchestration engine with parallel,
conditional execution, quality gates, and automated software development lifecycle capabilities.

Importing the package loads nothing else: subpackages, compatibility aliases and
public exports are all imported on first use.
"""

import importlib
import sys
from importlib.machinery import ModuleSpec
from types import ModuleType
from typing import Any

__version__ = "2.7.12"

# Compatibility aliases: sdlc_engine.<alias> is the module on the right
_SUBMODULE_MAP = {
    "orchestrator": "sdlc_engine.pipeline.orchestrator",
    "llm_call": "sdlc_engine.llm.llm_call",
    "checkpoint_manager": "sdlc_engine.pipeline.checkpoint_manager",
    "checkpointer": "sdlc_engine.pipeline.checkpointer",
    "recovery_handler": "sdlc_engine.quality.recovery_handler",
    "flow_state": "sdlc_engine.routing.flow_state",
    "policy_node_adapter": "sdlc_engine.routing.policy_node_adapter",
    "backup_manager": "sdlc_engine.session.backup_manager",
    "session_manager": "sdlc_engine.session.manager",
    "git_operations": "sdlc_engine.session.git_operations",
    "cache_system": "sdlc_engine.session.cache_system",
    "user_interaction": "sdlc_engine.pipeline.user_interaction",
    "coverage_analyzer": "sdlc_engine.analysis.coverage_analyzer",
    "call_graph_analyzer": "sdlc_engine.analysis.call_graph_analyzer",
    "complexity_calculator": "sdlc_engine.analysis.complexity_calculator",
    "quality_gate": "sdlc_engine.quality.gate",
    "test_generator": "sdlc_engine.quality.test_generator",
    "review_criteria": "sdlc_engine.quality.review_criteria",
    "task_validator": "sdlc_engine.quality.task_validator",
    "secrets_manager": "sdlc_engine.security.secrets_manager",
    "effect_ledger": "sdlc_engine.security.effect_ledger",
    "model_fallback": "sdlc_engine.llm.model_fallback",
    "token_manager": "sdlc_engine.llm.token_manager",
    "patterns": "sdlc_engine.llm.patterns",
    "decision_explainer": "sdlc_engine.llm.decision_explainer",
    "standards_integration": "sdlc_engine.standards.integration",
    "standards_selector": "sdlc_engine.standards.selector",
    "standard_selector": "sdlc_engine.standards.selector",
    "version_selector": "sdlc_engine.agents.version_selector",
    "uml_generators": "sdlc_engine.diagrams.uml.legacy_generator",
    "github": "sdlc_engine.integrations.github",
    "runtime_verification": "sdlc_engine.quality.runtime_verification",
    "sdlc_pipeline": "sdlc_engine.nodes",
    "selection": "sdlc_engine.agents",
    "skills": "sdlc_engine.agents",
    "context_sync": "sdlc_engine.context",
    "dependency_resolver": "sdlc_engine.pipeline.dependency_resolver",
    "liveness": "sdlc_engine.metrics.liveness",
    "parsers": "sdlc_engine.analysis.parsers",
    "preflight_guard": "sdlc_engine.security",
    "timeout_wrapper": "sdlc_engine.pipeline.timeout_wrapper",
    "conflict_resolver": "sdlc_engine.pipeline.conflict_resolver",
    "parallel_executor": "sdlc_engine.pipeline.parallel_executor",
    "subgraph": "sdlc_engine.pipeline.subgraph",
}


class _AliasFinder:
    """Import ``sdlc_engine.<alias>`` as its canonical module, only when asked for.

    Both the finder and the loader, so that the alias and the canonical name are
    the same module object and the canonical module keeps its own ``__spec__``.
    """

    def find_spec(self, fullname: str, path: Any = None, target: Any = None) -> ModuleSpec | None:
        """Claim the names listed in ``_SUBMODULE_MAP``.

        Args:
            fullname: Name being imported.
            path: Parent package path, unused.
            target: Module being reloaded, unused.

        Returns:
            ModuleSpec | None: Spec for an alias, None for any other name.
        """
        package, _, alias = fullname.partition(".")
        if package != __name__ or alias not in _SUBMODULE_MAP:
            return None
        return ModuleSpec(fullname, self, loader_state=_SUBMODULE_MAP[alias])

    def create_module(self, spec: ModuleSpec) -> None:
        """Import the canonical module before the alias name is registered.

        Args:
            spec: Alias spec; its ``loader_state`` becomes the imported module.
        """
        spec.loader_state = importlib.import_module(spec.loader_state)

    def exec_module(self, module: ModuleType) -> None:
        """Register the canonical module under the alias name.

        Args:
            module: Empty placeholder the import system created for the alias.
        """
        sys.modules[module.__spec__.name] = module.__spec__.loader_state


sys.meta_path[:] = [finder for finder in sys.meta_path if type(finder).__name__ != "_AliasFinder"]
sys.meta_path.append(_AliasFinder())

# Public exports catalogue - mapped to new canonical locations
_EXPORTS = {
    "FlowState": ("sdlc_engine.routing.flow_state", "FlowState"),
    "create_flow_graph": ("sdlc_engine.pipeline.orchestrator", "create_flow_graph"),
    "PolicyNodeAdapter": ("sdlc_engine.routing.policy_node_adapter", "PolicyNodeAdapter"),
    "with_hooks": ("sdlc_engine.shared.decorators.hooks_decorator", "with_hooks"),
    "CheckpointManager": ("sdlc_engine.pipeline.checkpoint_manager", "CheckpointManager"),
    "create_checkpoint_manager": ("sdlc_engine.pipeline.checkpoint_manager", "create_checkpoint_manager"),
    "MetricsCollector": ("sdlc_engine.metrics.collector", "MetricsCollector"),
    "create_metrics_collector": ("sdlc_engine.metrics.collector", "create_metrics_collector"),
    "RecoveryHandler": ("sdlc_engine.quality.recovery_handler", "RecoveryHandler"),
    "resume_from_checkpoint": ("sdlc_engine.quality.recovery_handler", "resume_from_checkpoint"),
    "ErrorLogger": ("sdlc_engine.shared.logging.error_logger", "ErrorLogger"),
    "create_logger": ("sdlc_engine.shared.logging.error_logger", "create_logger"),
    "BackupManager": ("sdlc_engine.session.backup_manager", "BackupManager"),
    "create_backup_manager": ("sdlc_engine.session.backup_manager", "create_backup_manager"),
}

__all__ = list(_EXPORTS.keys())

_LAZY_SUBMODULES = frozenset(
    {
        "pipeline",
        "nodes",
        "routing",
        "agents",
        "quality",
        "analysis",
        "llm",
        "standards",
        "sonarqube",
        "integrations",
        "mcp",
        "security",
        "context",
        "diagrams",
        "metrics",
        "session",
        "adapters",
        "shared",
        "console_bootstrap",
    }
)

# Backward compatibility names that work as attributes but not in import statements
_ATTRIBUTE_ALIASES = {
    "github_mcp": "sdlc_engine.integrations.github",
    "github_operation_router": "sdlc_engine.integrations.github",
}


def __getattr__(name: str) -> Any:
    """PEP 562 lazy attribute and submodule loader.

    Args:
        name: Export, subpackage or compatibility alias.

    Returns:
        Any: The exported object or module.

    Raises:
        AttributeError: When the name is unknown, or an alias or export cannot be imported.
    """
    failure = None
    if name in _EXPORTS:
        mod_name, attr_name = _EXPORTS[name]
        try:
            val = getattr(importlib.import_module(mod_name), attr_name)
            globals()[name] = val
            return val
        except (ImportError, AttributeError) as exc:
            failure = exc

    if name in _LAZY_SUBMODULES or name in _SUBMODULE_MAP or name in _ATTRIBUTE_ALIASES:
        try:
            module = importlib.import_module(_ATTRIBUTE_ALIASES.get(name, f"{__name__}.{name}"))
            globals()[name] = module
            return module
        except ImportError as exc:
            if name in _LAZY_SUBMODULES:
                raise
            failure = exc

    raise AttributeError(f"module {__name__!r} has no attribute {name!r}") from failure


def __dir__() -> list[str]:
    """List loaded names together with the ones that load on first use.

    Returns:
        list[str]: Sorted names.
    """
    return sorted({*globals(), *_EXPORTS, *_LAZY_SUBMODULES, *_SUBMODULE_MAP, *_ATTRIBUTE_ALIASES})
