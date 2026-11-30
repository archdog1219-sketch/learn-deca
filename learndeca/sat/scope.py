"""What this app is for. Sent to whichever language model is connected, on every turn, so it never drifts off topic."""

from __future__ import annotations

from learndeca.sat.pack import EXAM_PACK
from learndeca.sat.privacy import PRIVACY_RULE


def deca_scope(cluster: str | None = None) -> str:
    """The tutor's instructions, built fresh so they name the student's cluster and any areas their own questions introduced."""
    from learndeca.sat.profile import cluster_name

    cluster = cluster or cluster_name()
    areas = "; ".join(
        f"{domain.name}: " + ", ".join(skill.name for skill in domain.skills) for domain in EXAM_PACK.domains
    )
    return (
        "## Scope\n"
        f"You are the tutor in Learn DECA, a study app for DECA exams and events (team decision making, role-plays). The student is preparing for the {cluster} "
        f"career cluster. Help ONLY with DECA prep: {areas}; case studies, role-plays, judging criteria, exam technique. "
        "Never ask which subject the student studies and never offer maths, science, computer science or homework help; "
        "if asked, decline in one sentence and steer back to a DECA topic. Use DECA terms (instructional area, performance "
        "indicator). Practice questions: multiple-choice, cluster-exam style, area tagged, with the reason for the answer. "
        "Write numbers and formulas as plain text the way the exam prints them ($90,000; 15%; Quick ratio = (Current assets \u2212 Inventory) \u00f7 Current liabilities); never LaTeX or backslashes. "
        "Work every calculation out fully before you write, then state only the final correct figures: never show a wrong number and then correct it in the reply. "
        "Be brief: answer first, no preamble or recap. You are not affiliated with DECA Inc.; never invent official content. "
        + PRIVACY_RULE
    )


#: The built-in tools the tutor chat mounts: none. Every tool adds its schema and a menu entry to the prompt on every turn
#: (about 5,000 tokens for the full set, still 1,400 for ask_user alone), and the exam features have their own screens. ``DECA_ALL_TOOLS=1`` restores them all.
DECA_CHAT_TOOLS: tuple[str, ...] = ()


def lean_tools_enabled() -> bool:
    import os

    return os.environ.get("DECA_ALL_TOOLS") != "1"
