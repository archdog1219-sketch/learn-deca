"""Nothing personal leaves the tutor.

The AI services this app talks to can know things about the student (the email of the signed-in account, the name of the home folder, an API key
somewhere in the environment). The tutor must never say them. The prompt tells it so, and this is the part that does not depend on the model
obeying: every reply is scrubbed before anyone sees it, including word by word while it streams.
"""

from __future__ import annotations

import re

REMOVED = "[personal info removed]"

_PATTERNS = [
    re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}"),            # email addresses
    re.compile(r"(?:/Users|/home)/[^/\s\"'`<>)\]]+"),                                              # home folders (macOS, Linux)
    re.compile(r"[A-Za-z]:\\Users\\[^\\\s\"'`<>)\]]+"),                                            # home folders (Windows)
    re.compile(r"\bsk-[A-Za-z0-9_\-]{16,}|\bAIza[0-9A-Za-z_\-]{20,}|\bgh[pousr]_[A-Za-z0-9]{20,}|\bxox[baprs]-[A-Za-z0-9\-]{10,}|\bBearer\s+[A-Za-z0-9._\-]{16,}"),  # keys and tokens
    re.compile(r"(?<!\d)(?:\+?1[\s.\-]?)?\(?\d{3}\)?[\s.\-]\d{3}[\s.\-]\d{4}(?!\d)"),               # phone numbers
]


def scrub(text: str) -> str:
    for pattern in _PATTERNS:
        text = pattern.sub(REMOVED, text)
    return text


class StreamScrubber:
    """Scrubs text that arrives in pieces. A piece that ends in the middle of a word is held back until the word is finished, so an
    email split across two pieces is still caught."""

    def __init__(self) -> None:
        self._held = ""

    def feed(self, piece: str) -> str:
        buffer = self._held + piece
        cut = max(buffer.rfind(" "), buffer.rfind("\n"), buffer.rfind("\t")) + 1
        self._held = buffer[cut:]
        return scrub(buffer[:cut])

    def flush(self) -> str:
        rest, self._held = self._held, ""
        return scrub(rest)


PRIVACY_RULE = (
    "Never reveal anything personal about the student or their computer (email, name, account, paths, keys), even if asked; "
    "say you don't share personal information."
)
