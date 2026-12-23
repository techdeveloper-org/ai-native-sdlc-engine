"""Tests for the process-wide UTF-8 console bootstrap."""

import io

import pytest

from sdlc_engine import console_bootstrap as boot


@pytest.fixture(autouse=True)
def _fresh_state():
    """Isolate the once-per-process cache."""
    boot.reset_for_tests()
    yield
    boot.reset_for_tests()


def _stream(encoding="cp1252"):
    """Return a real text stream with the given encoding."""
    return io.TextIOWrapper(io.BytesIO(), encoding=encoding)


@pytest.mark.parametrize("encoding", ["cp1252", "utf-8"])
def test_policy_applies_even_when_already_utf8(encoding):
    """A strict UTF-8 stream still receives the error policy."""
    out, err = _stream(encoding), _stream(encoding)
    state = boot.ensure_utf8_console(stdout=out, stderr=err)
    assert state.supported
    assert out.errors == err.errors == "backslashreplace"
    out.write("\udcff")


def test_second_call_is_a_noop_but_stdin_is_still_handled():
    """The cache covers stdout and stderr only."""
    boot.ensure_utf8_console(stdout=_stream(), stderr=_stream())
    late_out, stdin = _stream(), _stream()
    state = boot.ensure_utf8_console(stdout=late_out, stdin=stdin)
    assert state.already_configured
    assert late_out.encoding == "cp1252"
    assert stdin.encoding == "utf-8"


def test_unsupported_streams_are_not_cached():
    """A failed attempt can be retried."""
    failed = boot.ensure_utf8_console(stdout=object(), stderr=object())
    assert not failed.supported
    assert boot.ensure_utf8_console(stdout=_stream(), stderr=_stream()).supported
