"""Tests that the Level 0 graph order matches the policy numbering."""

from sdlc_engine.pipeline.orchestrator import create_flow_graph


def test_level0_edges_follow_policy_order():
    """Windows path, encoding, then unicode, and retries restart at the top."""
    graph = create_flow_graph()
    if hasattr(graph, "get_graph"):
        edges = {(e.source, e.target) for e in graph.get_graph().edges}
    else:
        edges = set(graph.edges)
    assert {
        ("__start__", "preflight_guard_windows"),
        ("preflight_guard_windows", "preflight_guard_encoding"),
        ("preflight_guard_encoding", "preflight_guard_unicode"),
        ("preflight_guard_unicode", "preflight_guard_merge"),
        ("fix_preflight_guard", "preflight_guard_windows"),
    } <= edges
