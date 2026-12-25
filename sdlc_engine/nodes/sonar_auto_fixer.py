"""
SonarQube Auto-Fixer

Takes SonarQube/basic scan findings and generates fix instructions for Claude
to apply.  Implements a fix-verify loop that:

  1. Plans which findings to address (priority-sorted, capped at max_fixes).
  2. Generates Claude-compatible fix instructions per finding.
  3. Applies template-based fixes directly for common patterns.
  4. Re-scans to verify fixes reduced the finding count.
  5. Iterates up to max_iterations times if new issues appear.

Finding schema (from sonarqube_scanner.py):
    {
        "file":     str,   # relative path from project root
        "line":     int,   # 1-based line number
        "severity": str,   # CRITICAL | BLOCKER | MAJOR | MINOR | INFO
        "type":     str,   # BUG | VULNERABILITY | CODE_SMELL
        "rule":     str,   # e.g. "python:bare-except"
        "message":  str,   # human-readable description
    }

All functions are fail-safe: they never raise; errors are returned in the
result dict or logged at DEBUG level.

ASCII-only source (cp1252 safe for Windows).
Python 3.8+ compatible.
"""

from __future__ import annotations

import ast
import logging
import re
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Priority constants
# ---------------------------------------------------------------------------

_SEVERITY_ORDER: Dict[str, int] = {
    "BLOCKER": 0,
    "CRITICAL": 1,
    "MAJOR": 2,
    "MINOR": 3,
    "INFO": 4,
    "UNKNOWN": 5,
}

_TYPE_ORDER: Dict[str, int] = {
    "BUG": 0,
    "VULNERABILITY": 1,
    "CODE_SMELL": 2,
    "UNKNOWN": 3,
}

# Rules that have deterministic template fixes (no LLM required)
_TEMPLATE_RULES = {
    "python:bare-except",
    "python:unused-import",
    "python:hardcoded-credentials",
}

# Rules that need LLM guidance only (no safe auto-edit)
_LLM_ONLY_RULES = {
    "python:eval-exec",
    "python:function-too-long",
    "python:cognitive-complexity",
}

# Names whose string value is itself the credential, matching the scanner's keywords.
_CREDENTIAL_NAME = re.compile(r"(?i)(password|passwd|secret|api_key|apikey|token|auth)$")

# OWASP Top 10 (2021) category guidance, sourced from the sibling
# claude-global-library's application-security-core skill (SKILL.md
# "## OWASP Top 10 (2021)" section) rather than a vague "consult the
# guidelines" pointer. Keyed by keyword sets matched against the finding's
# rule id + message (lowercased); first match wins. Falls back to a
# generic OWASP pointer only when no keyword matches -- see
# _owasp_guidance_for_finding().
_OWASP_GUIDANCE: List["tuple[frozenset, str, str]"] = [
    (
        frozenset({"injection", "sql", "nosql", "xpath", "ldap", "command-injection", "os-command"}),
        "A03: Injection",
        "Use parameterized queries (prepared statements) for all database interactions "
        "without exception. Validate and sanitize all input server-side; allowlist expected "
        "characters/formats. Use ORM frameworks with parameterized queries -- avoid raw "
        "string concatenation in queries. Apply least privilege to the DB account used.",
    ),
    (
        frozenset({"xss", "cross-site-scripting"}),
        "A03: Injection (XSS)",
        "Escape/encode all user-controlled output for its rendering context (HTML, JS, URL, "
        "attribute). Prefer templating engines with auto-escaping enabled by default over "
        "manual string concatenation into HTML.",
    ),
    (
        frozenset({"path-traversal", "idor", "access-control", "authorization", "directory-listing"}),
        "A01: Broken Access Control",
        "Enforce access control server-side only -- never rely on client-side checks or hidden "
        "UI. Deny by default: require an explicit grant for every resource/action. Validate "
        "object-level authorization on every request (confirm the caller actually owns/can "
        "access the specific resource, not just that they are authenticated).",
    ),
    (
        frozenset({"weak-crypto", "insecure-hash", "md5", "sha1", "des", "cleartext", "plaintext-storage"}),
        "A02: Cryptographic Failures",
        "Use strong, current algorithms; MD5/SHA-1/DES and custom encryption schemes are "
        "deprecated -- do not use them for security purposes. Encrypt sensitive data in transit "
        "(TLS 1.2+) and at rest (AES-256-GCM); never store sensitive data in plaintext. Manage "
        "keys properly: rotate, store in a KMS/HSM, never hardcode in source.",
    ),
    (
        frozenset({"hardcoded-credentials", "hardcoded-secret", "hardcoded-password"}),
        "A02: Cryptographic Failures (secrets)",
        "Never hardcode credentials, API keys, or passwords in source. Load from a secrets "
        "manager or environment variables; ensure the value is not also committed to git history.",
    ),
    (
        frozenset({"auth", "authentication", "session", "credential-stuffing", "weak-password"}),
        "A07: Identification and Authentication Failures",
        "Use strong password hashing (Argon2id or bcrypt) with proper cost parameters. Rate "
        "limit and monitor authentication endpoints to detect credential stuffing. Invalidate "
        "sessions on logout, password change, and after an idle timeout.",
    ),
    (
        frozenset({"misconfiguration", "default-credentials", "verbose-error", "debug-enabled"}),
        "A05: Security Misconfiguration",
        "Remove or disable unused features, frameworks, components, and sample/debug files. "
        "Implement uniform error handling that never leaks stack traces, version numbers, or "
        "internal paths to the client. Automate hardening via infrastructure-as-code baselines "
        "rather than manual configuration.",
    ),
]

_GENERIC_OWASP_GUIDANCE = (
    "This finding did not match a specific OWASP category by rule/message keyword -- review "
    "against the full OWASP Top 10 (2021): Broken Access Control, Cryptographic Failures, "
    "Injection, Insecure Design, Security Misconfiguration, Vulnerable/Outdated Components, "
    "Authentication Failures, Software/Data Integrity Failures, Logging/Monitoring Failures, "
    "SSRF -- and apply the category's standard mitigation."
)


def _owasp_guidance_for_finding(rule: str, message: str) -> str:
    """Return real OWASP category guidance for a vulnerability finding.

    Matches the finding's rule id + message (lowercased, hyphen/underscore/
    space treated as word boundaries) against keyword sets drawn from the
    library's application-security-core skill. Falls back to a generic
    OWASP Top 10 pointer (still concrete -- lists all 10 categories) rather
    than an unresolved template placeholder when no keyword matches.

    Args:
        rule: SonarQube-style rule id, e.g. "python:sql-injection".
        message: Human-readable finding message from the scanner.

    Returns:
        A guidance string ready to embed in the fix instruction.
    """
    haystack = re.sub(r"[-_]", " ", (rule + " " + message).lower())
    haystack_tokens = set(haystack.split())

    for keywords, category, guidance in _OWASP_GUIDANCE:
        keyword_tokens = set()
        for kw in keywords:
            keyword_tokens.update(re.sub(r"[-_]", " ", kw).split())
        if haystack_tokens & keyword_tokens or any(kw in haystack for kw in keywords):
            return f"[{category}] {guidance}"

    return _GENERIC_OWASP_GUIDANCE


# ---------------------------------------------------------------------------
# 1. plan_fixes
# ---------------------------------------------------------------------------


def plan_fixes(
    findings: List[Dict[str, Any]],
    max_fixes: int = 10,
) -> List[Dict[str, Any]]:
    """Plan which findings to fix and in what order.

    Priority: CRITICAL > BLOCKER > MAJOR > MINOR
    Within same severity: BUG > VULNERABILITY > CODE_SMELL

    Args:
        findings:  List of finding dicts from the scanner.
        max_fixes: Maximum number of findings to return (default 10).

    Returns:
        List of finding dicts sorted by priority, capped at max_fixes.
    """
    if not findings:
        return []

    def _sort_key(f: Dict[str, Any]) -> tuple:
        sev = str(f.get("severity", "UNKNOWN")).upper()
        ftype = str(f.get("type", "UNKNOWN")).upper()
        return (
            _SEVERITY_ORDER.get(sev, 5),
            _TYPE_ORDER.get(ftype, 3),
            str(f.get("file", "")),
            int(f.get("line", 0)),
        )

    sorted_findings = sorted(findings, key=_sort_key)
    return sorted_findings[:max_fixes]


# ---------------------------------------------------------------------------
# Edit guards
# ---------------------------------------------------------------------------


def _binds_os_otherwise(node: ast.AST) -> bool:
    """Tell whether a node can make ``os`` something other than the ``os`` module.

    Args:
        node: Any node of a parsed module.

    Returns:
        True for an assignment, deletion, parameter, definition, capture or
        import that binds ``os`` differently, and for any ``*`` import.
    """
    if isinstance(node, ast.alias):
        bound = node.asname or node.name.split(".")[0]
        return bound == "*" or (bound == "os" and (node.asname is not None or node.name.split(".")[0] != "os"))
    if isinstance(node, ast.ImportFrom):
        return any(alias.name == "*" or (alias.asname or alias.name) == "os" for alias in node.names)
    if isinstance(node, ast.Name):
        return node.id == "os" and not isinstance(node.ctx, ast.Load)
    if isinstance(node, ast.arg):
        return node.arg == "os"
    return "os" in (getattr(node, "name", None), getattr(node, "rest", None))


def _imports_os_before(source: str, line_no: int) -> bool:
    """Tell whether ``os`` is the ``os`` module for a line that is about to use it.

    Args:
        source:  Full source text of a Python file.
        line_no: 1-based line that is about to use ``os``.

    Returns:
        False when no top-level ``import os`` stands above the line, when the
        file binds ``os`` any other way, or when it does not parse.
    """
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return False
    if any(_binds_os_otherwise(node) for node in ast.walk(tree)):
        return False
    return any(
        alias.asname is None and alias.name.split(".")[0] == "os"
        for node in tree.body
        if isinstance(node, ast.Import) and node.lineno < line_no
        for alias in node.names
    )


def _is_lone_credential_assignment(source: str, line_no: int, source_line: str) -> bool:
    """Tell whether replacing a whole line loses nothing but a credential literal.

    The line must be one complete statement of the file that assigns one string
    literal to one plain credential name, with nothing after the literal.

    Args:
        source:      Full source text of a Python file.
        line_no:     1-based line reported as a hard-coded credential.
        source_line: Text of the line that would be replaced.

    Returns:
        False for a call argument, a longer string that only contains a
        credential, a comment or second statement on the line, text inside a
        multi-line string, or a file that does not parse.
    """
    text = _printable(source_line).strip()
    try:
        alone = ast.parse(text).body
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return False
    if len(alone) != 1 or not isinstance(alone[0], ast.Assign):
        return False
    node = alone[0]
    value = node.value
    if len(node.targets) != 1 or not isinstance(node.targets[0], ast.Name):
        return False
    if not _CREDENTIAL_NAME.search(node.targets[0].id):
        return False
    if not isinstance(value, ast.Constant) or not isinstance(value.value, str):
        return False
    if value.end_col_offset != len(text.encode("utf-8")):
        return False
    return any(
        isinstance(other, ast.Assign) and other.lineno == line_no and ast.dump(other) == ast.dump(node)
        for other in ast.walk(tree)
    )


def _is_lone_unused_import(source: str, line_no: int) -> bool:
    """Tell whether a line can be deleted as an unused import.

    The line must be a whole import statement of one name, not from
    ``__future__``, and no other line may mention that name. This is checked
    against the current text, so a line number made stale by an earlier edit
    or an import that an earlier fix started to use is not deleted.

    Args:
        source:  Full current source text of a Python file.
        line_no: 1-based line reported as an unused import.

    Returns:
        True when deleting the line loses no other name.
    """
    lines = source.splitlines()
    if not 0 < line_no <= len(lines):
        return False
    try:
        alone = ast.parse(lines[line_no - 1].strip()).body
    except (SyntaxError, ValueError):
        return False
    if len(alone) != 1 or not isinstance(alone[0], (ast.Import, ast.ImportFrom)):
        return False
    node = alone[0]
    if getattr(node, "module", None) == "__future__" or len(node.names) != 1 or node.names[0].name == "*":
        return False
    name = node.names[0].asname or node.names[0].name.split(".")[0]
    pattern = re.compile(r"\b" + re.escape(name) + r"\b")
    return not any(pattern.search(line) for number, line in enumerate(lines, 1) if number != line_no)


# ---------------------------------------------------------------------------
# 2. generate_fix_instruction
# ---------------------------------------------------------------------------


def generate_fix_instruction(
    finding: Dict[str, Any],
    source_context: str = "",
) -> Dict[str, Any]:
    """Generate a Claude-compatible fix instruction for one finding.

    For a known template rule the function also supplies the exact code
    replacement so the caller can apply it without an LLM. A credential is
    replaced only when its line is a lone ``name = "..."`` assignment to a
    credential name and ``os`` is safely the ``os`` module there. Other
    credentials, and import lines that are not a single unused name, are left
    as ``llm`` findings.

    Args:
        finding:        A single finding dict.
        source_context: Optional pre-read source text of the affected file.
                        When provided, the function reads the specific line
                        directly instead of re-reading the file.

    Returns:
        Dict with keys:
            file (str):           Relative file path.
            line (int):           1-based line number.
            instruction (str):    Human-readable fix instruction.
            fix_type (str):       "auto" if a template fix is available,
                                  "llm" if an LLM is required.
            template_fix (str | None): The replacement line (or None for
                                       llm-type fixes).
    """
    file_path = str(finding.get("file", ""))
    line_no = int(finding.get("line", 0))
    rule = str(finding.get("rule", ""))
    message = str(finding.get("message", ""))
    severity = str(finding.get("severity", "UNKNOWN"))
    finding_type = str(finding.get("type", "UNKNOWN"))

    raw = source_context or _read_source(file_path)
    source = _printable(raw)
    lines = raw.splitlines()
    source_line = lines[line_no - 1] if 0 < line_no <= len(lines) else ""

    rule_lower = rule.lower()
    fix_type = "llm"
    template_fix: Optional[str] = None
    instruction = ""

    # ------------------------------------------------------------------
    # bare_except  ->  except Exception:
    # ------------------------------------------------------------------
    if "bare-except" in rule_lower:
        fix_type = "auto"
        if source_line:
            # Replace "except:" with "except Exception:" preserving indent
            template_fix = source_line.rstrip().replace("except:", "except Exception:", 1)
        else:
            template_fix = None
        instruction = (
            "Replace the bare 'except:' clause with 'except Exception:' "
            "(or a more specific exception type if the context is known). "
            "Bare except clauses also catch SystemExit and KeyboardInterrupt, "
            "which should not be silently swallowed."
        )

    # ------------------------------------------------------------------
    # eval_usage  ->  no code change: no line edit can replace eval/exec safely
    # ------------------------------------------------------------------
    elif "eval-exec" in rule_lower or "eval" in rule_lower:
        fix_type = "llm"
        instruction = (
            "Remove or replace eval()/exec(). "
            "For parsing data literals use ast.literal_eval(). "
            "For dynamic imports use importlib.import_module(). "
            "Add a comment explaining why the safer alternative is used."
        )

    # ------------------------------------------------------------------
    # unused_import  ->  remove the line
    # ------------------------------------------------------------------
    elif "unused-import" in rule_lower:
        if _is_lone_unused_import(source, line_no):
            fix_type = "auto"
            template_fix = ""  # empty string = delete this line
        instruction = (
            "Remove the unused import. "
            "If the import is needed at runtime for its side-effects "
            "(e.g. Django app registration), add a comment explaining why."
        )

    # ------------------------------------------------------------------
    # todo_fixme  ->  flag only, no code change
    # ------------------------------------------------------------------
    elif "todo" in rule_lower or "todo" in message.lower():
        fix_type = "llm"
        template_fix = None
        instruction = (
            "Review this TODO/FIXME/HACK comment. "
            "Either implement the described change, convert it to a tracked "
            "GitHub issue and remove the comment, or remove it entirely if "
            "it is no longer relevant."
        )

    # ------------------------------------------------------------------
    # hardcoded_password  ->  replace with os.environ.get("VAR_NAME")
    # ------------------------------------------------------------------
    elif "hardcoded-credentials" in rule_lower or "credential" in rule_lower:
        # Extract the variable name from the source line if possible
        var_name = _extract_var_name(source_line)
        env_var = var_name.upper() if var_name else "SECRET_VALUE"
        if _imports_os_before(source, line_no) and _is_lone_credential_assignment(source, line_no, source_line):
            fix_type = "auto"
            indent_str = source_line[: len(source_line) - len(source_line.lstrip())]
            template_fix = indent_str + f'{var_name} = os.environ.get("{env_var}", "")'
        instruction = (
            f"Move the hardcoded credential to an environment variable. "
            f'Replace the literal with os.environ.get("{env_var}") '
            f"and document the variable in .env.example. "
            f"Never commit credentials to source control."
        )

    # ------------------------------------------------------------------
    # function_too_long  ->  suggest split (no auto-fix)
    # ------------------------------------------------------------------
    elif "function-too-long" in rule_lower:
        fix_type = "llm"
        template_fix = None
        instruction = (
            "This function exceeds the 50-line threshold. "
            "Extract cohesive blocks into well-named helper functions. "
            "Use the Single Responsibility Principle as a guide: "
            "each helper should do exactly one thing. "
            "Consider whether parts of the logic belong in a separate class."
        )

    # ------------------------------------------------------------------
    # cognitive / cyclomatic complexity  ->  suggest refactor (no auto-fix)
    # ------------------------------------------------------------------
    elif "complexity" in rule_lower or "complexity" in message.lower():
        fix_type = "llm"
        template_fix = None
        instruction = (
            "Reduce cyclomatic/cognitive complexity. "
            "Strategies: "
            "(1) Replace long if/elif chains with a dispatch dict or strategy pattern. "
            "(2) Use early returns to flatten nesting. "
            "(3) Extract nested loops and conditions into named helper functions. "
            "(4) Replace complex boolean expressions with descriptive variables."
        )

    # ------------------------------------------------------------------
    # vulnerability (generic)
    # ------------------------------------------------------------------
    elif finding_type == "VULNERABILITY":
        fix_type = "llm"
        template_fix = None
        owasp_guidance = _owasp_guidance_for_finding(rule, message)
        instruction = (
            f"Security vulnerability detected ({rule}): {message}. "
            f"{owasp_guidance} "
            "Do not suppress this finding without documented justification. "
            "Review the affected code carefully before applying any change."
        )

    # ------------------------------------------------------------------
    # fallback
    # ------------------------------------------------------------------
    else:
        fix_type = "llm"
        template_fix = None
        instruction = (
            f"Fix the {severity} {finding_type} finding: {message}. "
            "Apply the minimal change needed. "
            "Do not alter logic or formatting outside the affected area. "
            "Add or update a unit test if the change affects testable behaviour."
        )

    return {
        "file": file_path,
        "line": line_no,
        "instruction": instruction,
        "fix_type": fix_type,
        "template_fix": template_fix,
    }


# ---------------------------------------------------------------------------
# 3. apply_template_fix
# ---------------------------------------------------------------------------


def apply_template_fix(
    file_path: str,
    fix: Dict[str, Any],
) -> Dict[str, Any]:
    """Apply a template-based fix directly to a file.

    Only for fix_type="auto" fixes.  Creates a .bak backup before editing.
    Verifies the file parses correctly after the edit; restores from backup
    if ast.parse fails. Bytes outside the edited line, including line endings
    and bytes that are not UTF-8, are written back unchanged.

    Args:
        file_path: Absolute or relative path to the file to modify.
        fix:       Fix instruction dict as returned by generate_fix_instruction.

    Returns:
        Dict with keys:
            applied (bool):         True if the fix was written to disk.
            backup_created (bool):  True if a .bak file was created.
            error (str | None):     Error message if applied is False.
    """
    result: Dict[str, Any] = {
        "applied": False,
        "backup_created": False,
        "error": None,
    }

    if fix.get("fix_type") != "auto":
        result["error"] = "fix_type is not 'auto'; skipping apply"
        return result

    template_fix = fix.get("template_fix")
    if template_fix is None:
        result["error"] = "template_fix is None; nothing to apply"
        return result

    line_no = int(fix.get("line", 0))
    if line_no <= 0:
        result["error"] = f"invalid line number: {line_no}"
        return result

    p = Path(file_path)
    if not p.exists():
        result["error"] = f"file does not exist: {file_path}"
        return result

    # Read original content
    try:
        original_text = p.read_bytes().decode("utf-8", errors="surrogateescape")
    except Exception as exc:
        result["error"] = f"could not read file: {exc}"
        return result

    original_lines = original_text.splitlines(keepends=True)
    if line_no > len(original_lines):
        result["error"] = f"line {line_no} is out of range " f"(file has {len(original_lines)} lines)"
        return result

    # Create backup
    backup_path = p.with_suffix(p.suffix + ".bak")
    try:
        shutil.copy2(str(p), str(backup_path))
        result["backup_created"] = True
    except Exception as exc:
        result["error"] = f"could not create backup: {exc}"
        return result

    # Build new content
    idx = line_no - 1  # 0-based index
    if template_fix == "":
        # Empty string sentinel -> delete the line
        new_lines = original_lines[:idx] + original_lines[idx + 1 :]
    else:
        # Replace the line; preserve the original line ending
        original_ending = ""
        orig_line = original_lines[idx]
        if orig_line.endswith("\r\n"):
            original_ending = "\r\n"
        elif orig_line.endswith("\n"):
            original_ending = "\n"
        elif orig_line.endswith("\r"):
            original_ending = "\r"

        new_line = template_fix.rstrip("\r\n") + original_ending
        new_lines = original_lines[:idx] + [new_line] + original_lines[idx + 1 :]

    new_text = "".join(new_lines)
    if original_text.startswith("\ufeff") and not new_text.startswith("\ufeff"):
        new_text = "\ufeff" + new_text

    # Verify parse (Python files only)
    if p.suffix == ".py":
        try:
            ast.parse(_printable(new_text), filename=str(p))
        except SyntaxError as exc:
            # Restore from backup
            try:
                shutil.copy2(str(backup_path), str(p))
            except OSError as restore_exc:
                logger.debug("sonar_auto_fixer: backup restore failed: %s", restore_exc)
            result["error"] = f"syntax error after applying fix (restored from backup): {exc}"
            return result

    # Write new content
    try:
        p.write_bytes(new_text.encode("utf-8", errors="surrogateescape"))
        result["applied"] = True
    except Exception as exc:
        # Attempt to restore from backup
        try:
            shutil.copy2(str(backup_path), str(p))
        except OSError as restore_exc:
            logger.debug("sonar_auto_fixer: backup restore failed: %s", restore_exc)
        result["error"] = f"could not write file: {exc}"

    return result


# ---------------------------------------------------------------------------
# 4. run_fix_loop
# ---------------------------------------------------------------------------


def run_fix_loop(
    project_root: str,
    findings: List[Dict[str, Any]],
    max_iterations: int = 3,
) -> Dict[str, Any]:
    """Run the fix-verify loop. Edits files under project_root in place.

    Steps per iteration:
        1. Plan fixes from current findings list.
        2. Apply template fixes (auto-fixable ones).
        3. Re-scan the files named by the initial findings (run_basic_scan).
           Findings in non-Python files cannot be re-scanned and are kept.
        4. If findings remain, repeat (up to max_iterations per call; the
           limit is not tracked per file across calls).
        5. Stop early if no progress (same count after fix attempt).

    Args:
        project_root:    Absolute path to the project root directory.
        findings:        Initial list of findings to work through.
        max_iterations:  Maximum fix-verify cycles (default 3).

    Returns:
        Dict with keys:
            iterations (int):            Number of iterations completed.
            findings_initial (int):      Count at the start.
            findings_fixed (int):        Count resolved by auto-fixes.
            findings_remaining (int):    Count after all iterations.
            fixes_applied (list):        Per-fix result records.
            llm_fixes_needed (list):     Findings requiring LLM intervention.
            success (bool):              True if all auto-fixable findings resolved.
            files_changed (list):        Files a template fix was written to.
            files_with_findings_left (list): Files that still have findings.

        Both file lists are also logged as warnings when not empty.
    """
    # Lazy import to avoid circular dependency
    try:
        from . import sonarqube_scanner as _scanner
    except ImportError:
        _scanner = None  # type: ignore[assignment]

    result: Dict[str, Any] = {
        "iterations": 0,
        "findings_initial": len(findings),
        "findings_fixed": 0,
        "findings_remaining": len(findings),
        "fixes_applied": [],
        "llm_fixes_needed": [],
        "success": False,
        "files_changed": [],
        "files_with_findings_left": [],
    }

    if not findings:
        result["success"] = True
        return result

    current_findings = list(findings)
    initial_count = len(findings)
    scoped_files = sorted({str(f.get("file", "")) for f in findings if f.get("file")})
    all_fixes_applied: List[Dict[str, Any]] = []
    llm_needed: List[Dict[str, Any]] = []

    for iteration in range(1, max_iterations + 1):
        result["iterations"] = iteration
        prev_count = len(current_findings)

        # Step 1: plan
        planned = plan_fixes(current_findings, max_fixes=10)
        if not planned:
            break

        # Step 2: generate and apply template fixes
        iteration_applied = 0
        iteration_llm: List[Dict[str, Any]] = []

        for finding in planned:
            abs_path = _resolve_abs_path(project_root, finding.get("file", ""))
            fix_instruction = generate_fix_instruction({**finding, "file": abs_path})

            fix_record: Dict[str, Any] = {
                "file": finding.get("file", ""),
                "line": finding.get("line", 0),
                "rule": finding.get("rule", ""),
                "severity": finding.get("severity", ""),
                "fix_type": fix_instruction["fix_type"],
                "applied": False,
                "error": None,
            }

            if fix_instruction["fix_type"] == "auto":
                apply_result = apply_template_fix(abs_path, fix_instruction)
                fix_record["applied"] = apply_result["applied"]
                fix_record["error"] = apply_result.get("error")
                if apply_result["applied"]:
                    iteration_applied += 1
            else:
                iteration_llm.append(finding)

            all_fixes_applied.append(fix_record)

        # Accumulate unique LLM-needed findings (avoid duplicates)
        _seen_llm = {(f.get("file"), f.get("line"), f.get("rule")) for f in llm_needed}
        for f in iteration_llm:
            key = (f.get("file"), f.get("line"), f.get("rule"))
            if key not in _seen_llm:
                llm_needed.append(f)
                _seen_llm.add(key)

        # Step 3: re-scan to verify
        new_count = prev_count
        if iteration_applied > 0 and _scanner is not None:
            try:
                scan_result = _scanner.run_basic_scan(project_root, scoped_files)
                if scan_result.get("scan_success"):
                    unscanned = [f for f in current_findings if not str(f.get("file", "")).endswith(".py")]
                    current_findings = scan_result.get("findings", []) + unscanned
                    new_count = len(current_findings)
                else:
                    logger.debug(
                        "Re-scan failed on iteration %d: %s",
                        iteration,
                        scan_result.get("error"),
                    )
            except Exception as exc:
                logger.debug("Re-scan error on iteration %d: %s", iteration, exc)
        elif iteration_applied == 0:
            # Nothing was auto-applied; no point re-scanning
            break

        # Step 4: stop if no progress
        if new_count >= prev_count and iteration_applied > 0:
            logger.debug(
                "No progress in iteration %d (%d -> %d findings); stopping",
                iteration,
                prev_count,
                new_count,
            )
            break

        # Stop if all findings resolved
        if new_count == 0:
            break

    # Build final counts
    final_remaining = len(current_findings) if _scanner is not None else len(findings)
    fixed_count = max(0, initial_count - final_remaining)

    # Determine success: all auto-fixable findings resolved
    auto_fixable_in_plan = sum(1 for r in all_fixes_applied if r.get("fix_type") == "auto")
    auto_fixes_applied = sum(1 for r in all_fixes_applied if r.get("applied") is True)
    success = auto_fixable_in_plan > 0 and auto_fixes_applied == auto_fixable_in_plan

    result["findings_fixed"] = fixed_count
    result["findings_remaining"] = final_remaining
    result["fixes_applied"] = all_fixes_applied
    result["llm_fixes_needed"] = llm_needed
    result["success"] = success
    result["files_changed"] = sorted({str(r["file"]) for r in all_fixes_applied if r["applied"]})
    result["files_with_findings_left"] = sorted({str(f.get("file", "")) for f in current_findings})

    if result["files_changed"]:
        logger.warning(
            "SonarQube auto-fix rewrote files in place (a .bak beside each holds the text before the last edit): %s",
            ", ".join(result["files_changed"]),
        )
    if result["files_with_findings_left"]:
        logger.warning(
            "SonarQube auto-fix left %d finding(s) after %d iteration(s) in: %s",
            final_remaining,
            result["iterations"],
            ", ".join(result["files_with_findings_left"]),
        )

    return result


# ---------------------------------------------------------------------------
# 5. get_fix_summary
# ---------------------------------------------------------------------------


def get_fix_summary(fix_result: Dict[str, Any]) -> str:
    """Generate a human-readable summary of the fix loop results.

    Suitable for logging and PR comment bodies.

    Args:
        fix_result: The dict returned by run_fix_loop.

    Returns:
        Formatted multi-line summary string.
    """
    iterations = int(fix_result.get("iterations", 0))
    initial = int(fix_result.get("findings_initial", 0))
    fixed = int(fix_result.get("findings_fixed", 0))
    remaining = int(fix_result.get("findings_remaining", 0))
    success = bool(fix_result.get("success", False))
    fixes_applied = fix_result.get("fixes_applied", [])
    llm_needed = fix_result.get("llm_fixes_needed", [])

    auto_count = sum(1 for f in fixes_applied if f.get("fix_type") == "auto")
    auto_ok = sum(1 for f in fixes_applied if f.get("applied") is True)
    auto_failed = auto_count - auto_ok

    lines: List[str] = [
        "## SonarQube Auto-Fix Summary",
        "",
        f"- **Initial findings:** {initial}",
        f"- **Auto-fixed:** {fixed}",
        f"- **Remaining:** {remaining}",
        f"- **Iterations:** {iterations}",
        f"- **Status:** {'SUCCESS' if success else 'PARTIAL / NEEDS REVIEW'}",
        "",
    ]

    if fixes_applied:
        lines.append("### Template Fixes Applied")
        lines.append("")
        applied_records = [f for f in fixes_applied if f.get("applied") is True]
        if applied_records:
            for rec in applied_records:
                lines.append(
                    f"- `{rec.get('file', 'unknown')}` "
                    f"line {rec.get('line', '?')} "
                    f"({rec.get('severity', '?')} {rec.get('rule', '?')})"
                )
        else:
            lines.append("- None applied successfully")
        lines.append("")

    if auto_failed > 0:
        lines.append("### Template Fixes That Failed")
        lines.append("")
        failed_records = [f for f in fixes_applied if f.get("fix_type") == "auto" and not f.get("applied")]
        for rec in failed_records:
            err = rec.get("error") or "unknown error"
            lines.append(f"- `{rec.get('file', 'unknown')}` " f"line {rec.get('line', '?')}: {err}")
        lines.append("")

    if llm_needed:
        lines.append("### Findings Requiring Manual / LLM Review")
        lines.append("")
        for finding in llm_needed:
            sev = finding.get("severity", "?")
            ftype = finding.get("type", "?")
            ffile = finding.get("file", "unknown")
            fline = finding.get("line", "?")
            msg = finding.get("message", "")
            lines.append(f"- **{sev} {ftype}** `{ffile}`:{fline} - {msg}")
        lines.append("")

    if remaining == 0:
        lines.append("> All findings resolved by auto-fix loop.")
    elif success:
        lines.append("> All auto-fixable findings resolved. Manual review needed for the rest.")
    else:
        lines.append("> Some auto-fixes could not be applied. See failures above.")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _read_source(file_path: str) -> str:
    """Read a whole source file, keeping non-UTF-8 bytes as surrogates.

    Returns empty string on error.
    """
    if not file_path:
        return ""
    try:
        return Path(file_path).read_text(encoding="utf-8", errors="surrogateescape")
    except OSError as exc:
        logger.debug("Could not read %s: %s", file_path, exc)
    return ""


def _printable(text: str) -> str:
    """Replace surrogate-escaped bytes and drop a UTF-8 BOM so the text can be parsed.

    Args:
        text: Source decoded with ``errors="surrogateescape"``.

    Returns:
        The same lines, with U+FFFD where a byte was not UTF-8 and without a
        leading byte order mark, which ``ast.parse`` rejects.
    """
    return text.encode("utf-8", errors="surrogateescape").decode("utf-8-sig", errors="replace")


def _extract_var_name(source_line: str) -> str:
    """Extract the left-hand side variable name from an assignment line.

    Example: '    password = "secret"' -> 'password'

    Returns empty string if extraction fails.
    """
    try:
        stripped = source_line.strip()
        if "=" in stripped:
            lhs = stripped.split("=", 1)[0].strip()
            # Accept simple identifiers only
            if lhs.isidentifier():
                return lhs
    except Exception as exc:
        logger.debug("sonar_auto_fixer: LHS extraction failed: %s", exc)
    return ""


def _resolve_abs_path(project_root: str, relative_path: str) -> str:
    """Join project_root and relative_path into an absolute string path."""
    try:
        root = Path(project_root)
        full = root / relative_path
        return str(full)
    except Exception:
        return relative_path
