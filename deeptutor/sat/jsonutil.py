"""Find a JSON object inside model output that may wrap it in prose or code fences."""

from __future__ import annotations

def find_json_object(text: str, start_at: int = 0) -> tuple[int, int] | None:
    """Span (start, end_exclusive) of the first balanced ``{...}`` at or after ``start_at``."""
    start = text.find("{", start_at)
    if start < 0:
        return None
    depth, in_str, esc = 0, False, False
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch in '"”':
                in_str = False
        elif ch in '"“':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return start, i + 1
    return None


def outer_json_object(text: str) -> str | None:
    span = find_json_object(text)
    return text[span[0] : span[1]] if span else None


