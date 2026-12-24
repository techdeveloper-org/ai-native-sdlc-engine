"""Importing the package stays cheap and every compatibility alias still resolves (#377).

Each check runs in a fresh interpreter, because the test process has usually
imported most of the engine already.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[1]
_HEAVY = ("sdlc_engine.pipeline", "sdlc_engine.llm", "sdlc_engine.nodes", "langgraph", "anthropic")


def _run(code: str) -> None:
    """Run code in a clean interpreter that imports this checkout.

    Args:
        code: Python source; a failed assert fails the calling test.
    """
    path = os.pathsep.join([str(_REPO), *filter(None, sys.path)])
    env = {**os.environ, "PYTHONPATH": path, "PYTHONDONTWRITEBYTECODE": "1"}
    done = subprocess.run(
        [sys.executable, "-c", code],
        cwd=_REPO,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
    )
    assert done.returncode == 0, done.stderr[-4000:]


@pytest.mark.parametrize("module", ["sdlc_engine", "sdlc_engine.mcp.servers.sdlc.server"])
def test_import_loads_no_pipeline_or_llm_module(module):
    _run(
        f"import sys, {module}\n"
        f"heavy = {_HEAVY!r}\n"
        "loaded = [n for n in sys.modules if any(n == h or n.startswith(h + '.') for h in heavy)]\n"
        "assert not loaded, loaded\n"
    )


def test_every_alias_is_its_canonical_module_in_each_import_form():
    _run(
        "import importlib, sys, sdlc_engine\n"
        "assert sdlc_engine._SUBMODULE_MAP\n"
        "for alias, target in sdlc_engine._SUBMODULE_MAP.items():\n"
        "    scope = {}\n"
        "    exec(f'import sdlc_engine.{alias} as dotted', scope)\n"
        "    exec(f'from sdlc_engine import {alias} as named', scope)\n"
        "    canonical = importlib.import_module(target)\n"
        "    assert scope['dotted'] is canonical, alias\n"
        "    assert scope['named'] is canonical, alias\n"
        "    assert sys.modules[f'sdlc_engine.{alias}'] is canonical, alias\n"
        "    assert canonical.__name__ == target == canonical.__spec__.name, alias\n"
    )


def test_attribute_access_alone_resolves_aliases_exports_and_subpackages():
    _run(
        "import sdlc_engine\n"
        "names = [*sdlc_engine._SUBMODULE_MAP, *sdlc_engine._ATTRIBUTE_ALIASES,\n"
        "         *sdlc_engine._LAZY_SUBMODULES, *sdlc_engine.__all__]\n"
        "for name in names:\n"
        "    assert getattr(sdlc_engine, name) is not None, name\n"
        "    assert name in dir(sdlc_engine), name\n"
        "assert not hasattr(sdlc_engine, 'no_such_name')\n"
    )


def test_patch_targets_and_submodules_resolve_through_an_alias():
    _run(
        "from unittest.mock import patch\n"
        "with patch('sdlc_engine.call_graph_analyzer.analyze_impact_before_change', 'patched'):\n"
        "    from sdlc_engine.analysis import call_graph_analyzer\n"
        "    assert call_graph_analyzer.analyze_impact_before_change == 'patched'\n"
        "import sdlc_engine.selection.selector as through_alias\n"
        "with patch('sdlc_engine.selection.selector.build_lexicon', 'patched'):\n"
        "    assert through_alias.build_lexicon == 'patched'\n"
    )


def test_reloading_the_package_keeps_one_alias_finder():
    _run(
        "import importlib, sys, sdlc_engine\n"
        "importlib.reload(sdlc_engine)\n"
        "assert [type(f).__name__ for f in sys.meta_path].count('_AliasFinder') == 1\n"
        "import sdlc_engine.quality_gate\n"
    )
