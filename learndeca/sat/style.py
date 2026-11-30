"""Tutor styles: how the explanation is written, never what is correct."""

from __future__ import annotations

from learndeca.sat.explain_base import BASE_SYSTEM

DEFAULT_STYLE = "coach"

STYLES: dict[str, dict[str, str]] = {
    "coach": {
        "label": "Coach",
        "blurb": "Direct. The fastest route to the answer and the traps behind it.",
        "text": "Style: a direct coach. Lead with the fastest way to spot the answer, name the trap that makes "
        "the wrong choices tempting, and end with one habit to remember.",
    },
    "teacher": {
        "label": "Teacher",
        "blurb": "Step by step. Defines terms and checks you understood.",
        "text": "Style: a patient teacher. Go step by step, define any term the student might not know, "
        "and finish by asking one short question that checks they understood the idea.",
    },
    "buddy": {
        "label": "Study buddy",
        "blurb": "Curious. Asks you things instead of lecturing.",
        "text": "Style: a curious study partner. Talk casually, ask the student what they noticed, walk through "
        "the reasoning as a shared discovery, and end with a similar mini-question for them to try.",
    },
    "strict": {
        "label": "Strict",
        "blurb": "Terse. Only the key fix.",
        "text": "Style: strict and terse. Maximum 60 words: the one error to fix and the correct step. "
        "No encouragement, no extras.",
    },
}


def style_system(style: str | None) -> str:
    chosen = STYLES.get(style or "", STYLES[DEFAULT_STYLE])
    return f"{BASE_SYSTEM}\n{chosen['text']}"
