# error-handling-patterns

**Library source:** `claude-global-library/skills/error-handling-patterns/SKILL.md` (970 lines)
**Status:** active

---

## 1. Mandate for this task

`unicode_scan.py` owns a shallow typed hierarchy; the fixer translates at the layer boundary rather than leaking `OSError`.

## 2. Concrete actions

- Create the hierarchy `UnicodeScanError` -> `StrictDecodeError`, `LossySequenceError`, `BidiControlError`, `ControlCharacterError`, `LineEndingViolation`, with fields mirroring `EncodingSecurityException` at `encoding_scan.py:96-117`.
- `console_bootstrap` must not use `errors="replace"`; use `backslashreplace` and record `lossless`.
- Containment rejection records a typed `PreflightPathEscapeError` carrying candidate and root.
- Add no new broad `except Exception`; the four containment sites fail closed and loud (I3).

## 3. Constraints

Registry IDs: S039, S040, S041, S042, S043, S044, S045, S046, S047

See `../02-CONSTRAINT-REGISTRY.md` for the full text and enforcement type of each.

## 4. Acceptance check

`grep -rn 'errors="replace"' sdlc_engine/security/` returns no output; a test asserts an out-of-root target leaves the file byte-identical and records an error.

## 5. Bearing on deferred work

R2 owns narrowing the 19 existing broad handlers.
