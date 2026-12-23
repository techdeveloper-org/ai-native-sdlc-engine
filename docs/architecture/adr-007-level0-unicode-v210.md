# ADR-007: Level 0 Unicode policy v2.1.0

**Status:** Accepted (2026-12-23, issue #352)

## Decisions

1. **One console bootstrap** at package top level, so entry points can use it without importing `sdlc_engine.security`.
2. **`backslashreplace`, not `replace`**, on every stream, including streams that are already UTF-8.
3. **Text findings are report-only.** No repair exists for them; gating on them would exhaust retries.
4. **One constructor for writable paths** in the fixer. Outside-root, linked and non-regular targets fail closed and are reported.
5. **Node order follows policy numbering:** paths, encoding, Unicode. Retries restart at the first node.
6. **Retry bound lives in `routing/step_keys.py`**, avoiding a routing-to-security import cycle.

7. **The push gate keeps its own stream setup.** Its package is installed and launched on its own, so it must not import the engine.

## Consequences

Scripts that can be launched by file path add the repository root to `sys.path` before importing the bootstrap.
