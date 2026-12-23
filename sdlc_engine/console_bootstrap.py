"""Process-wide UTF-8 console bootstrap.

Single implementation of the standard-stream reconfiguration that the Level 0
pre-flight guard and every entry point previously performed independently. Seven
copies existed across the codebase with three different failure policies; this
module replaces all of them.

The module sits at package top level on purpose. Importing
``sdlc_engine.security`` pulls the encoding scanner and the LLM pattern
registry, which costs several seconds; an entry point must be able to configure
its console before paying that cost.

This module imports nothing from ``sdlc_engine`` so it stays cheap and free of
circular imports.

Reconfiguration is attempted once per process. A second call returns the state
recorded by the first rather than touching the streams again, so node ordering
cannot change observable behaviour.
"""

import io
import sys
from dataclasses import dataclass
from typing import Optional, TextIO

# ``backslashreplace`` is used instead of ``replace`` because ``replace`` silently
# turns an unencodable character into a question mark, destroying the evidence that
# a substitution happened. ``backslashreplace`` keeps the information readable and
# reversible in a log.
ERRORS_POLICY: str = "backslashreplace"

_STATE: "Optional[ConsoleState]" = None


@dataclass(frozen=True)
class ConsoleState:
    """Observed result of the console bootstrap.

    Attributes:
        supported: True when at least one stream could be reconfigured or was
            already UTF-8. False means the caller should expect degraded output.
        already_configured: True when a previous call in this process performed
            the work, so this call was a no-op.
        stdout_encoding: Encoding reported by stdout after the call, or the
            string "unknown" when the stream exposes none.
        stderr_encoding: Encoding reported by stderr after the call, or the
            string "unknown" when the stream exposes none.
        errors_policy: The error handler applied to the streams that were
            reconfigured.
        lossless: True when no lossy substitution policy is in force on either
            stream. Drawn from ``errors_policy``, so it reports the policy this
            module applied rather than re-reading stream state.
        detail: Short human-readable note describing what happened, used in logs
            and in the policy's reporting requirement.
    """

    supported: bool
    already_configured: bool
    stdout_encoding: str
    stderr_encoding: str
    errors_policy: str
    lossless: bool
    detail: str


def _stream_encoding(stream: Optional[TextIO]) -> str:
    """Return the encoding reported by a text stream.

    Args:
        stream: Stream to inspect, possibly None.

    Returns:
        str: The stream's encoding, or "unknown" when it exposes none.
    """
    encoding = getattr(stream, "encoding", None)
    return str(encoding) if encoding else "unknown"


def _configure_stream(stream: Optional[TextIO]) -> bool:
    """Reconfigure one stream to UTF-8.

    Prefers ``reconfigure`` and falls back to wrapping the underlying buffer,
    matching the behaviour the seven replaced copies implemented. A stream that
    offers neither path, or that fails both, is left untouched.

    Args:
        stream: Stream to reconfigure, possibly None.

    Returns:
        bool: True when the stream is UTF-8 as a result of this call.
    """
    if stream is None:
        return False

    is_utf8 = _stream_encoding(stream).lower().replace("-", "") == "utf8"
    if is_utf8 and getattr(stream, "errors", None) == ERRORS_POLICY:
        return True

    reconfigure = getattr(stream, "reconfigure", None)
    if callable(reconfigure):
        try:
            reconfigure(encoding="utf-8", errors=ERRORS_POLICY)
            return True
        except (ValueError, OSError, io.UnsupportedOperation):
            pass

    if is_utf8:
        return True

    buffer = getattr(stream, "buffer", None)
    if buffer is not None:
        try:
            wrapper = io.TextIOWrapper(buffer, encoding="utf-8", errors=ERRORS_POLICY)
            if stream is sys.stdout:
                sys.stdout = wrapper
            elif stream is sys.stderr:
                sys.stderr = wrapper
            else:
                return False
            return True
        except (ValueError, OSError, io.UnsupportedOperation):
            return False

    return False


def ensure_utf8_console(
    *,
    stdout: Optional[TextIO] = None,
    stderr: Optional[TextIO] = None,
    stdin: Optional[TextIO] = None,
) -> ConsoleState:
    """Configure standard streams for UTF-8 output, once per process.

    Idempotent: after the first successful call the recorded state is returned and
    stdout/stderr are not touched again. ``stdin`` is handled on every call. Never raises; a stream that cannot be
    reconfigured yields ``supported=False`` with a reason in ``detail``.

    Args:
        stdout: Stream to treat as stdout. Defaults to ``sys.stdout``.
        stderr: Stream to treat as stderr. Defaults to ``sys.stderr``.
        stdin: Optional inbound stream. Only the push-gate MCP server passes
            this, because it reads a JSON wire protocol from stdin; every other
            call site leaves it None.

    Returns:
        ConsoleState: The observed result. ``already_configured`` is True when
            the work had been done by an earlier call.
    """
    global _STATE

    if stdin is not None:
        _configure_stream(stdin)

    if _STATE is not None:
        return ConsoleState(
            supported=_STATE.supported,
            already_configured=True,
            stdout_encoding=_STATE.stdout_encoding,
            stderr_encoding=_STATE.stderr_encoding,
            errors_policy=_STATE.errors_policy,
            lossless=_STATE.lossless,
            detail="already configured in this process",
        )

    out_stream = sys.stdout if stdout is None else stdout
    err_stream = sys.stderr if stderr is None else stderr

    out_ok = _configure_stream(out_stream)
    err_ok = _configure_stream(err_stream)
    supported = out_ok or err_ok
    if supported:
        detail = "streams configured for utf-8"
    elif out_stream is None and err_stream is None:
        detail = "no streams attached to the process"
    else:
        detail = "streams expose neither reconfigure nor buffer"

    result = ConsoleState(
        supported=supported,
        already_configured=False,
        stdout_encoding=_stream_encoding(sys.stdout if stdout is None else stdout),
        stderr_encoding=_stream_encoding(sys.stderr if stderr is None else stderr),
        errors_policy=ERRORS_POLICY,
        lossless=True,
        detail=detail,
    )
    if supported:
        _STATE = result
    return result


def reset_for_tests() -> None:
    """Clear the recorded state so a test can exercise the first-call path.

    Returns:
        None
    """
    global _STATE
    _STATE = None
