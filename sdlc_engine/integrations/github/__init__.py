"""github package -- GitHub integration, MCP, routing, facade, and merge validation.

Re-exports all public symbols from sub-modules so callers can use:
    from sdlc_engine.integrations.github import GitHubIntegration
    from sdlc_engine.integrations.github import GitHubMCP, PYGITHUB_AVAILABLE
    from sdlc_engine.integrations.github import GitHubOperationRouter
    from sdlc_engine.integrations.github import GitHubFacade, IssueResult, PRResult
    from sdlc_engine.integrations.github import check_merge_conflicts_bulletproof

Imports the pipeline package first: the two import each other, and this order is
the one in which every name exists when it is asked for.
"""

import sdlc_engine.pipeline  # noqa: F401  # isort: skip

from .facade import BranchResult, GitHubFacade, IssueResult, MergeResult, PRResult, PushResult  # noqa: F401
from .integration import GitHubIntegration  # noqa: F401
from .merge_validation import (  # noqa: F401
    check_merge_conflicts_bulletproof,
    detect_git_conflict_markers,
    detect_project_type_for_validation,
    test_merge_locally,
    validate_project_after_merge,
)
from .operation_router import GitHubOperationRouter  # noqa: F401

try:
    from .mcp import PYGITHUB_AVAILABLE, GitHubMCP  # noqa: F401
except ImportError:
    PYGITHUB_AVAILABLE = False  # noqa: F841
