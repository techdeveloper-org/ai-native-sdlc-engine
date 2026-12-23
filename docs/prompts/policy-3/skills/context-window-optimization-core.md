# context-window-optimization-core

**Library source:** `claude-global-library/skills/context-window-optimization-core/SKILL.md` (577 lines)
**Used by:** context-engineering-agent
**Status:** active

---

## 1. Mandate for this task

Serve the implementable surface as addressable regions, not whole files. Whole-file delivery of the three large modules is ~31K tokens; the usable slice is ~9K.

## 2. Concrete actions

- Cap any delivered region at 200 lines: `preflight_recovery.py` only as 39-330 and 552-720; `encoding_scan.py` only as 96-215 and 591-694; `orchestrator.py` only as 588-627.
- Keep the two policies and the `FlowState` preflight block as protected anchors in every relevant envelope.
- Enforce a 12K-token ceiling on delivered code per implementer.
- Never deliver `encoding_scan.py` 220-590 — unchanged by this task.

## 3. Constraints

Registry IDs: S234, S235, S236, S237, S238, S239, S240

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

No agent envelope exceeds 200 lines of any single file or 12K tokens of code.

## 5. Bearing on deferred work

P1 (performance) inherits the region discipline when it touches the same files.
