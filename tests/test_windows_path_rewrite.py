"""Behaviour of the Windows path analyser and comment-only fixer (issues #358, #360).

Paths are assembled at run time so this module does not violate the rule it tests.
"""

import os

import pytest

from sdlc_engine.routing.preflight_guard_routes import route_after_preflight_guard
from sdlc_engine.security import scan_utils
from sdlc_engine.security.path_scan import (
    ambiguous_escape_lines,
    analyze_source,
    classify_value,
    forward_slash_lines,
    is_advisory_file,
    rewrite_source,
)
from sdlc_engine.security.preflight_nodes import node_windows_path_check
from sdlc_engine.security.preflight_recovery import fix_preflight_guard_issues

BS = chr(92)


def win(*parts, sep=BS):
    """Join path parts with a backslash separator."""
    return sep.join(parts)


def comment(path):
    """Build a source file whose only path is in a comment."""
    return "x = 1  # see {}\n".format(path)


def assign(literal_body, prefix="r"):
    """Build a one-line assignment of a string literal."""
    return 'A = {}"{}"\n'.format(prefix, literal_body)


@pytest.mark.parametrize("folder", ["Jos\u00e9", "R&D", "a,b", "Bob's", "My Documents"])
def test_converts_a_comment_path_completely(folder):
    """No separator is left behind after an unusual folder name."""
    updated, fixed, left = rewrite_source(comment(win("C:", folder, "x")))
    assert updated == comment("C:/{}/x".format(folder))
    assert len(fixed) == 1 and not left


@pytest.mark.parametrize(
    "source",
    [
        'A = r"{}"\n'.format(win("C:", "a")),
        'open(r"{}")\n'.format(win("C:", "a")),
        'f = open(r"{}")\nf.name.split(x)\n'.format(win("C:", "a")),
        'import os\nos.makedirs(r"{}")\n'.format(win("C:", "a")),
        'A = rb"{}"\n'.format(win("C:", "a")),
        'A = "C:" "{}Users"\n'.format(BS * 2),
        "open('C:{0}{0}Bob{0}'s{0}{0}dir')\n".format(BS),
    ],
)
def test_code_strings_are_reported_and_never_rewritten(source):
    """A path in code keeps every byte, however it is used."""
    updated, fixed, left = rewrite_source(source)
    assert updated == source
    assert not fixed and len(left) == 1


@pytest.mark.parametrize(
    "source",
    [
        assign("v:" + BS + "." + BS + "d"),
        assign("C:" + BS + "d+"),
        assign("Press y:" + BS * 2 + " to go", prefix=""),
        assign("as f:" + BS + "n    pass", prefix=""),
    ],
)
def test_regexes_prompts_and_escapes_are_not_paths(source):
    """Lookalikes are neither flagged nor rewritten."""
    assert analyze_source(source) == []


@pytest.mark.parametrize(
    "source",
    [
        'ok = p.startswith(r"{}")\n'.format(win("C:", "Users")),
        'ok = p == r"{}"\n'.format(win("C:", "Users")),
        'm = "see {} now"\n'.format(win("C:", "a", sep=BS * 2)),
        'u = f"{}{{x}}"\n'.format("C:" + BS * 2),
        'p = r"{}"\ndef broken(:\n'.format(win("C:", "a")),
    ],
)
def test_unsafe_cases_are_reported_and_left_untouched(source):
    """A literal that cannot be converted safely keeps every byte."""
    updated, fixed, left = rewrite_source(source)
    assert updated == source
    assert not fixed and left and left[0].reason


def test_allow_marker_exempts_a_line():
    """A marked line is deliberate."""
    assert analyze_source(assign(win("C:", "a")).rstrip() + "  # path-ok\n") == []


def test_classify_value_reasons():
    """Only a value that is entirely one path is convertible."""
    assert classify_value(win("C:", "Users")) == ("fix", "")
    assert classify_value("see " + win("C:", "Users"))[0] == "report"
    assert classify_value("plain text")[0] == "none"


def test_test_files_are_advisory():
    """Fixture paths in test modules are never rewritten."""
    assert is_advisory_file("tests/data.py") and is_advisory_file("pkg/test_x.py")
    assert not is_advisory_file("pkg/latest.py")


def test_fixer_preserves_bom_and_crlf_and_is_idempotent(tmp_path, monkeypatch):
    """Only the separators change on disk, and a second run changes nothing."""
    target = tmp_path / "m.py"
    body = "A = 1  # {}\r\nB = 2\r\n"
    target.write_bytes(b"\xef\xbb\xbf" + body.format(win("C:", "x")).encode())
    state = {"project_root": str(tmp_path), "encoding_check": True, "windows_path_check": False}
    fix_preflight_guard_issues(state)
    first = target.read_bytes()
    fix_preflight_guard_issues(state)
    assert first == b"\xef\xbb\xbf" + body.format("C:/x").encode() == target.read_bytes()


def test_truncated_scan_fails_instead_of_passing(tmp_path, monkeypatch):
    """Unchecked files are never reported as clean."""
    monkeypatch.setattr(scan_utils, "PATH_SCAN_CAP", 2)
    for name in ("a.py", "b.py", "c.py"):
        (tmp_path / name).write_text("x = 1\n", encoding="utf-8")
    result = node_windows_path_check({"project_root": str(tmp_path)})
    assert result["windows_path_check"] is False
    assert "truncated" in result["windows_path_check_error"]


@pytest.mark.parametrize(
    "source",
    [
        'from re import compile\ncompile(r"{}")\n'.format(win("C:", "temp", "app") + BS + ".log$"),
        'PAT = r"{}"\n'.format(win("C:", "temp", "app") + BS + ".log$"),
        'match s:\n    case r"{}":\n        pass\n'.format(win("C:", "app")),
        'r"{}".split(x)\n'.format(win("C:", "x", "y")),
        'subprocess.run(["cmd", r"{}"])\n'.format(win("C:", "t", "run.bat")),
        'p = r"{}" + r"{}b"\n'.format(win("C:", "a"), BS),
        "# {} files match {}d+{}.log\n".format(win("C:", "tmp"), BS, BS),
        "# copy {} to {}{}srv{}share\n".format(win("C:", "tmp"), BS, BS, BS),
    ],
)
def test_reviewer_corruption_cases_are_left_untouched(source):
    """Inputs that an earlier draft crashed on or damaged keep every byte."""
    assert rewrite_source(source)[0] == source


@pytest.mark.parametrize(
    "value",
    [
        "C:\temp",
        win("C:", "t"),
        win("C:", "..", "x"),
        '{"p":"' + win("C:", "data") + '"}',
        "type " + win("C:", "t.txt") + " > out.txt",
    ],
)
def test_reviewer_silent_misses_are_now_reported(value):
    """These were not flagged at all."""
    assert classify_value(value)[0] != "none"


def test_marker_must_be_the_whole_word():
    """A comment that merely contains the marker text exempts nothing."""
    assert analyze_source(assign(win("C:", "a")).rstrip() + "  # filepath-okay\n")


def test_deeply_nested_file_is_reported_not_crashed():
    """A recursion limit never aborts the scan."""
    source = assign(win("C:", "a")) + "q = " + "+".join(['"a"'] * 3000) + "\n"
    assert rewrite_source(source)[0] == source
    assert analyze_source(source)


def test_manual_only_failure_is_not_retried(tmp_path, monkeypatch):
    """Nothing auto-fixable means no retry loop."""
    (tmp_path / "m.py").write_text(assign("see " + win("C:", "a")), encoding="utf-8")
    state = node_windows_path_check({"project_root": str(tmp_path)})
    assert state["windows_path_manual_only"] is True
    state.update(preflight_status="FAILED", unicode_check=True, encoding_check=True)
    assert route_after_preflight_guard(state) == "level1_session"


@pytest.mark.parametrize(
    "value",
    ["C:\temp\new", "C:\backup\r2", "D:\reports\nightly", "C:\temp\file.txt", "C:\new folder", "c:\temp"],
)
def test_paths_eaten_by_escapes_are_reported(value):
    """A path Python turned into control characters is surfaced."""
    assert classify_value(value)[0] == "report"


@pytest.mark.parametrize("value", ["D:\n", "F:\nGrade", "f:\n    pass"])
def test_labels_followed_by_newlines_are_ignored(value):
    """A drive-like label is not a path."""
    assert classify_value(value) == ("none", "")


@pytest.mark.parametrize(
    "source",
    [
        'r"{}"\n'.format(win("C:", "", "v") + BS + "d$"),
        'p.removeprefix(r"{}")\n'.format(win("C:", "a")),
        'p.__eq__(r"{}")\n'.format(win("C:", "a")),
        'fnmatch(p, r"{}")\n'.format(win("C:", "a")),
        'from subprocess import run\nrun([r"{}"])\n'.format(win("C:", "t", "r.bat")),
        'import subprocess as sp\nsp.run([r"{}"])\n'.format(win("C:", "t", "r.bat")),
        'ROOT = r"{}"\nok = p == ROOT\n'.format(win("C:", "a")),
    ],
)
def test_second_round_behaviour_changes_are_prevented(source):
    """Values whose characters matter at run time keep every byte."""
    assert rewrite_source(source)[0] == source


def test_doubled_separators_in_a_comment_are_converted():
    """An escaped-style path written in a comment still converts."""
    source = comment(win("C:", "data", "records.csv", sep=BS * 2))
    assert rewrite_source(source)[0] == comment("C:/data/records.csv")


@pytest.mark.parametrize("drive", "ABFHKQZabfhkqz")
@pytest.mark.parametrize(
    "tail",
    [
        "\new folder\report.csv",
        "\temp files\\y.txt",
        "\nVidia\\drv",
        "\nightly build\\x",
        "\bin\\x",
        "\reports\nightly.log",
    ],
)
def test_eaten_escape_on_other_drives_only_warns_whatever_follows(tmp_path, drive, tail):
    """A later segment or file extension never turns the warning into a failure."""
    (tmp_path / "m.py").write_text("P = {!r}\n".format(drive + ":" + tail), encoding="utf-8")
    result = node_windows_path_check({"project_root": str(tmp_path)})
    assert result["windows_path_check"] is True
    assert result["windows_path_warnings"] == ["Possible path with a backslash eaten by an escape: m.py:1"]


@pytest.mark.parametrize(
    "value",
    [
        "a:\tfirst\nb:\tsecond.txt",
        "Q:\nOpen it\nSee README.md",
        "q:\tmatch \\d+",
    ],
)
def test_ordinary_multi_part_strings_never_fail(tmp_path, value):
    """Text with later escapes, extensions or backslashes is not a failure."""
    (tmp_path / "m.py").write_text("P = {!r}\n".format(value), encoding="utf-8")
    result = node_windows_path_check({"project_root": str(tmp_path)})
    assert result["windows_path_check"] is True
    assert result["windows_path_violating_files"] == []


@pytest.mark.parametrize(
    "tail",
    [
        ",sep='{0}t'",
        ",sep='{0}x1f'",
        ",delim={0}t",
        ",x{0}n)",
        "({0}t)",
        ";end='{0}r{0}n'",
    ],
)
def test_comment_with_a_non_separator_backslash_is_only_reported(tail):
    """An escape written after the path keeps its backslash."""
    source = comment(win("C:", "tmp") + tail.format(BS))
    updated, fixed, left = rewrite_source(source)
    assert updated == source
    assert not fixed and len(left) == 1


@pytest.mark.parametrize("drive", "CcDdEeGg")
@pytest.mark.parametrize("tail", ["\new", "\tEMP", "\no", "\ab", "\tv", "\n2", "\new(1)"])
def test_single_name_fails_for_the_common_drives(drive, tail):
    """On these letters any eaten escape is a path."""
    assert classify_value(drive + ":" + tail)[0] == "report"


@pytest.mark.parametrize(
    "value",
    [
        "F:\new",
        "H:\temp",
        "F:\tEMP",
        "F:\no",
        "F:\ab",
        "F:\tv",
        "F:\n2",
        "F:\new(1)",
        "x:\tvalue",
        "y:\nyes",
        "n:\nnone",
        "Q:\nanswer",
        "q:\tvalue",
        "b:\ndef",
        "a:\nfoo",
    ],
)
def test_single_name_on_other_drives_warns_and_never_fails(tmp_path, caplog, value):
    """It reads like ordinary text, so it is surfaced without failing the run."""
    (tmp_path / "m.py").write_text("P = {!r}\n".format(value), encoding="utf-8")
    result = node_windows_path_check({"project_root": str(tmp_path)})
    assert result["windows_path_check"] is True
    assert result["windows_path_warnings"] == ["Possible path with a backslash eaten by an escape: m.py:1"]
    assert "(warning only): m.py:1" in caplog.text


@pytest.mark.parametrize(
    "source",
    [
        'P = "F:\\new"  # path-ok\n',
        '''"""F:\\new"""\n''',
        'P = "Note:\\nfoo"\n',
        'P = "n:\\n    pass"\n',
    ],
)
def test_eaten_escape_warning_skips_marked_docstrings_and_labels(source):
    """Nothing to warn about."""
    assert ambiguous_escape_lines(source) == []


@pytest.mark.parametrize("value", ["Note:\n", "Note:\nfoo", "Q:\nWhat is it?", "x:\ty", "A:\nB", "n:\n    pass"])
def test_ordinary_strings_with_a_colon_and_escape_are_not_paths(value):
    """A word or label followed by a newline or tab is left alone."""
    assert classify_value(value) == ("none", "")


@pytest.mark.parametrize(
    "source",
    [
        'P = "{}"\n'.format(win("C:", "Users").replace(BS, "/")),
        'P = f"{}/{{name}}"\n'.format(win("z:", "data").replace(BS, "/")),
        "x = 1  # see {} for details\n".format(win("D:", "tmp").replace(BS, "/")),
        'P = "{}"\n'.format("E:" + "/"),
        'def broken(:\n    P = "{}"\n'.format(win("C:", "a").replace(BS, "/")),
    ],
)
def test_forward_slash_drive_paths_warn_and_never_fail(tmp_path, caplog, source):
    """They are logged with file and line, and the check still passes."""
    (tmp_path / "m.py").write_text(source, encoding="utf-8")
    result = node_windows_path_check({"project_root": str(tmp_path)})
    assert result["windows_path_check"] is True
    assert result["windows_path_violating_files"] == []
    assert "Forward-slash drive path (warning only): m.py:" in caplog.text


@pytest.mark.parametrize(
    "source",
    [
        'U = "file:///{}"\n'.format(win("C:", "a").replace(BS, "/")),
        'U = "https://example.com/a"\nV = "s3://bucket"\nF = "%s:/%s"\n',
        '"""Example {} only."""\n'.format(win("C:", "a").replace(BS, "/")),
        'P = "{}"  # path-ok\n'.format(win("C:", "a").replace(BS, "/")),
    ],
)
def test_forward_slash_warning_skips_urls_docstrings_and_marked_lines(source):
    """Nothing to warn about."""
    assert forward_slash_lines(source) == []


def test_truncation_is_mentioned_beside_violations(tmp_path, monkeypatch):
    """A violation never hides that some files were not checked."""
    monkeypatch.setattr(scan_utils, "PATH_SCAN_CAP", 2)
    for name in ("a.py", "b.py", "c.py"):
        (tmp_path / name).write_text(assign(win("C:", "a")), encoding="utf-8")
    error = node_windows_path_check({"project_root": str(tmp_path)})["windows_path_check_error"]
    assert "Backslash paths found" in error and "truncated" in error


@pytest.mark.skipif(os.name == "nt", reason="POSIX permission bits")
def test_fixer_keeps_the_executable_bit(tmp_path):
    """Rewriting a script must not stop it from being runnable."""
    target = tmp_path / "run.py"
    target.write_text("# {}\n".format(win("C:", "x")), encoding="utf-8")
    target.chmod(0o755)
    fix_preflight_guard_issues({"project_root": str(tmp_path), "encoding_check": True, "windows_path_check": False})
    assert target.stat().st_mode & 0o777 == 0o755
