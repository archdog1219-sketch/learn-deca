"""The review queue: questions the student last got wrong, longest-waiting first, until they answer them right."""

from __future__ import annotations

from deeptutor.sat.attempts import Attempt


def open_misses(attempts: list[Attempt]) -> list[str]:
    latest: dict[str, Attempt] = {}
    for att in sorted(attempts, key=lambda x: x.occurred_at):
        if att.question_ref:
            latest[att.question_ref] = att
    return [ref for ref, att in sorted(latest.items(), key=lambda kv: kv[1].occurred_at) if not att.correct]
