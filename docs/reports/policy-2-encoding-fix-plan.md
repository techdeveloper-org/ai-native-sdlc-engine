# Policy 2 (encoding-validation) permanent fix plan (#363)

## Root causes
- A character list stood in for Python's grammar, and nothing checked that a rewrite preserved meaning.
- Detection and fixing were separate logic with no "report only" outcome.
- The scan-cap, test-file and retry rules of Policy 1 had not reached Policy 2.
- The policy text described behaviour that was never checked against code.

## Rule
The auto-fix changes a file only when that cannot change what a running program does.

| Defect | Action |
|---|---|
| Leading BOM(s), rest is UTF-8, no other coding cookie | Strip all |
| NBSP or U+202F blocking a file that does not parse, outside indentation | Replace with a space; write only if the result parses |
| Smart quotes, zero-width and bidi characters | Report only |
| ZWNJ, ZWJ in a file that parses | Leave alone |
| Null byte, non-UTF-8, other coding cookie | Report only |
| Test files | Warn only |

More than 5000 files fails the check. Findings nothing can auto-fix are not retried.

## Test cases
1. ZWNJ and ZWJ identifiers that parse are not flagged and not changed.
2. Smart quotes, including a clean pair, are reported and unchanged.
3. `return<ZWSP>x` is reported and unchanged.
4. NBSP in a non-parsing line is fixed; in indentation it is reported.
5. NBSP inside strings, comments and f-string format specs is untouched.
6. Fixing one NBSP leaves U+2028 text, CRLF endings and non-ASCII names byte-identical.
7. BOM is stripped with CRLF preserved; a double BOM is stripped completely.
8. BOM with a non-UTF-8 cookie, and a `utf-7` cookie, are reported and unchanged.
9. Null byte, UTF-16 and cp1252 are reported and unchanged.
10. A defective file under `tests/` is not flagged and not changed.
11. A truncated scan fails the check.
12. A manual-only failure goes straight to Level 1.
13. A second run changes nothing.
14. Backup or post-write validation failure leaves the original bytes.

## Out of scope
`_audit_text_integrity` (report-only, Policy 3) still caps silently at 500.
