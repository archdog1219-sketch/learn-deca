"""Deterministic guard so students never see raw text math like ``(x*2x)^2 = y``.

Runs on every model output. Safe cases are wrapped in ``$...$`` and converted to
LaTeX; ambiguous ones set ``needs_rewrite`` so the caller can ask for one cheap
rewrite. Code, existing math, markdown emphasis and dollar amounts are left alone.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re

_MASK = "\x00{}\x00"
_MASK_RE = re.compile(r"\x00(\d+)\x00")
# Order matters: fenced code, inline code, display math, then pandoc-style inline math
# (opener followed by non-space; closer preceded by non-space and not followed by a digit).
_PROTECTED = [
    re.compile(r"```.*?```", re.S),
    re.compile(r"`[^`\n]+`"),
    re.compile(r"\$\$.*?\$\$", re.S),
    re.compile(r"\\\[.*?\\\]", re.S),
    re.compile(r"\\\(.*?\\\)", re.S),
    re.compile(r"(?<![\\$])\$(?=[^\s$])(?:[^$\\\n]|\\.)+?(?<=[^\s\\])\$(?!\d)"),
]
_FUNCS = {"sin", "cos", "tan", "log", "ln", "exp", "abs"}
_OPERATORS = {"+", "-", "=", "<", ">", "<=", ">=", "/", "^", "*"}
_ENGLISH_SINGLES = {"a", "A", "I"}


@dataclass(frozen=True)
class LintResult:
    text: str
    fixed: bool
    needs_rewrite: bool
    issues: list[str] = field(default_factory=list)


def _is_trigger(tok: str, prev_is_math: bool, next_is_math: bool) -> bool:
    if re.search(r"\w\^[\w(]|\)\^[\w(]", tok) or "sqrt(" in tok:
        return True
    if re.search(r"[\w)]\*[\w(]", tok):
        return True
    return tok == "*" and prev_is_math and next_is_math


def _is_math_token(tok: str) -> bool:
    core = tok.rstrip(".,;:!?")
    if not core or core in _ENGLISH_SINGLES:
        return False
    if core in _OPERATORS or core in {"(", ")"}:
        return True
    if core.startswith("*") or core.endswith("*") or core.startswith("_"):
        return False  # markdown emphasis
    if re.fullmatch(r"[A-Za-z]{2,}", core) and core not in _FUNCS:
        return False
    return bool(re.search(r"[\d^*()=+\-/<>]|^[A-Za-z]$|sqrt", core))


def _to_latex(span: str) -> str:
    span = re.sub(r"sqrt\(([^()]*)\)", r"\\sqrt{\1}", span)
    span = re.sub(r"\^\(([^()]*)\)", r"^{\1}", span)
    span = re.sub(r"\^(\w{2,})", r"^{\1}", span)
    span = span.replace("<=", r"\le ").replace(">=", r"\ge ")
    span = re.sub(r"\s\*\s", r" \\cdot ", span)
    return re.sub(r"\s{2,}", " ", span).strip()


def _lint_line(line: str, issues: list[str]) -> tuple[str, bool, bool]:
    bullet = re.match(r"^(\s*(?:[*+-]|\d+\.)\s+)", line)
    prefix = bullet.group(1) if bullet else ""
    body = line[len(prefix):]
    tokens = [(m.start(), m.end(), m.group()) for m in re.finditer(r"\S+", body)]
    math = [_is_math_token(t) and not _MASK_RE.search(t) for _, _, t in tokens]
    out, fixed, rewrite, i, cursor = [], False, False, 0, 0
    while i < len(tokens):
        if not math[i]:
            i += 1
            continue
        j = i
        while j + 1 < len(tokens) and math[j + 1]:
            j += 1
        triggered = any(
            _is_trigger(tokens[k][2], k > i and math[k - 1], k < j and math[k + 1]) for k in range(i, j + 1)
        )
        if triggered:
            start, end = tokens[i][0], tokens[j][1]
            span = body[start:end]
            trailing = re.search(r"[.,;:!?]+$", span)
            tail = trailing.group() if trailing else ""
            span = span[: len(span) - len(tail)]
            if re.search(r"[\w)]\*[\w(]", span):
                rewrite = True
                issues.append(f"'{span}' uses * for multiplication; write it as LaTeX (e.g. \\cdot)")
            else:
                out.append(body[cursor:start])
                out.append(f"${_to_latex(span)}${tail}")
                cursor = end
                fixed = True
        i = j + 1
    out.append(body[cursor:])
    return prefix + "".join(out), fixed, rewrite


def lint_math(text: str) -> LintResult:
    saved: list[str] = []

    def mask(m: re.Match) -> str:
        saved.append(m.group())
        return _MASK.format(len(saved) - 1)

    work = text
    for pattern in _PROTECTED:
        work = pattern.sub(mask, work)
    issues: list[str] = []
    lines, fixed, rewrite = [], False, False
    for line in work.split("\n"):
        new, f, r = _lint_line(line, issues)
        lines.append(new)
        fixed, rewrite = fixed or f, rewrite or r
    result = "\n".join(lines)
    while _MASK_RE.search(result):
        result = _MASK_RE.sub(lambda m: saved[int(m.group(1))], result)
    return LintResult(text=result, fixed=fixed, needs_rewrite=rewrite, issues=issues)
