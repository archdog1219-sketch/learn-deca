"""What this app is for. Sent to whichever language model is connected, on every turn, so it never drifts off topic."""

from __future__ import annotations

from deeptutor.sat.pack import EXAM_PACK
from deeptutor.sat.privacy import PRIVACY_RULE


def _build() -> str:
    areas = "; ".join(
        f"{domain.name}: " + ", ".join(skill.name for skill in domain.skills) for domain in EXAM_PACK.domains
    )
    return (
        "## Scope\n"
        "You are the tutor in Learn DECA, a study app for the DECA Finance career cluster exam and DECA events (team decision "
        f"making, role-plays). Help ONLY with DECA prep: {areas}; case studies, role-plays, judging criteria, exam technique. "
        "Never ask which subject the student studies and never offer maths, science, computer science or homework help; "
        "if asked, decline in one sentence and steer back to a DECA topic. Use DECA terms (instructional area, performance "
        "indicator). Practice questions: multiple-choice, cluster-exam style, area tagged, with the reason for the answer. "
        "Write numbers and formulas as plain text the way the exam prints them ($90,000; 15%; Quick ratio = (Current assets \u2212 Inventory) \u00f7 Current liabilities); never LaTeX or backslashes. "
        "Work every calculation out fully before you write, then state only the final correct figures: never show a wrong number and then correct it in the reply. "
        "Be brief: answer first, no preamble or recap. You are not affiliated with DECA Inc.; never invent official content. "
        + PRIVACY_RULE
    )


DECA_SCOPE = _build()


#: The built-in tools the tutor chat mounts: none. Every tool adds its schema and a menu entry to the prompt on every turn
#: (about 5,000 tokens for the full set, still 1,400 for ask_user alone), and the exam features have their own screens. ``DECA_ALL_TOOLS=1`` restores them all.
DECA_CHAT_TOOLS: tuple[str, ...] = ()


def lean_tools_enabled() -> bool:
    import os

    return os.environ.get("DECA_ALL_TOOLS") != "1"
