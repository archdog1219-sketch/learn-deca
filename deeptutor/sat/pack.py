"""The exam-pack seam: sections, domains and skills for one exam.

DECA Tutor ships one pack: the Finance career cluster exam.
"""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Literal


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


@dataclass(frozen=True)
class Skill:
    id: str
    name: str
    domain_id: str


@dataclass(frozen=True)
class Domain:
    id: str
    name: str
    section: Literal["core", "finance"]
    skills: tuple[Skill, ...]


@dataclass(frozen=True)
class ExamPack:
    id: str
    name: str
    domains: tuple[Domain, ...]

    def skills(self) -> list[Skill]:
        return [skill for domain in self.domains for skill in domain.skills]

    def skill(self, skill_id: str) -> Skill:
        for skill in self.skills():
            if skill.id == skill_id:
                return skill
        raise KeyError(skill_id)


def _domain(name: str, section: Literal["core", "finance"], areas: list[tuple[str, str]]) -> Domain:
    """A group of instructional areas. Each area is one skill, identified by its DECA code (FI, PD, ...)."""
    domain_id = slug(name)
    return Domain(
        id=domain_id,
        name=name,
        section=section,
        skills=tuple(Skill(id=code.lower(), name=area, domain_id=domain_id) for code, area in areas),
    )


# The Finance career cluster exam (Accounting Applications, Business Finance, Financial Consulting and Financial
# Services Team Decision Making). Every question on it is tagged with a performance indicator whose two-letter
# prefix is an instructional area. DECA's exam does not print the area names, so the names below are inferred
# from the prefixes and the indicators under them; the grouping into two paths is ours.
EXAM_PACK = ExamPack(
    id="deca-finance",
    name="DECA Finance Cluster",
    domains=(
        _domain("Finance Essentials", "finance", [
            ("FI", "Financial Analysis"), ("FM", "Financial-Information Management"),
            ("RM", "Risk Management"), ("EC", "Economics"), ("BL", "Business Law")]),
        _domain("Business Foundations", "core", [
            ("PD", "Professional Development"), ("EI", "Emotional Intelligence"),
            ("CO", "Communication Skills"), ("CR", "Customer Relations"), ("OP", "Operations"),
            ("NF", "Information Management"), ("SM", "Strategic Management"), ("MK", "Marketing"),
            ("HR", "Human Resources Management"), ("EN", "Entrepreneurship"), ("OTHER", "Other topics")]),
    ),
)
