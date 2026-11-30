"""The exam-pack seam: sections, domains and skills for the exam being studied.

The built-in areas are the Finance cluster's and the business core's. Any other DECA cluster works too: the two-letter code on each question's performance
indicator (MP:012, PR:045, ...) becomes an area of its own the first time a question with it is imported, and the student can give it a proper name.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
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
_BASE = ExamPack(
    id="deca",
    name="DECA exam practice",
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

CUSTOM_DOMAIN_NAME = "Areas from your questions"


def _areas_path():
    from learndeca.services.path_service import get_path_service

    return get_path_service().get_settings_file("sat_areas")


def load_custom_areas() -> dict[str, str]:
    """Areas found in questions the student imported, as {code: name}. The name starts as the code and can be changed."""
    try:
        data = json.loads(_areas_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in data.items() if isinstance(k, str) and isinstance(v, str)} if isinstance(data, dict) else {}


def _save_custom_areas(areas: dict[str, str]) -> None:
    path = _areas_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(areas, indent=2, sort_keys=True), encoding="utf-8")


_CODE = re.compile(r"^[a-z]{2}$")


def register_area(code: str) -> str | None:
    """Make a new area for a performance-indicator prefix the app has not seen. Returns its skill id, or None if the code is not a two-letter code."""
    code = (code or "").strip().lower()
    if not _CODE.match(code):
        return None
    if code in {s.id for s in _BASE.skills()}:
        return code
    areas = load_custom_areas()
    if code not in areas:
        areas[code] = code.upper()
        _save_custom_areas(areas)
    return code


def rename_area(code: str, name: str) -> bool:
    """Give an area found in the student's questions a proper name. Built-in areas keep their names."""
    code = (code or "").strip().lower()
    name = " ".join((name or "").split())[:60]
    areas = load_custom_areas()
    if code not in areas or not name:
        return False
    areas[code] = name
    _save_custom_areas(areas)
    return True


class LivePack:
    """The built-in areas plus any the student's own questions introduced. Read on every use, so a new area shows up as soon as it exists."""

    id = _BASE.id
    name = _BASE.name

    @property
    def domains(self) -> tuple[Domain, ...]:
        custom = load_custom_areas()
        if not custom:
            return _BASE.domains
        domain_id = slug(CUSTOM_DOMAIN_NAME)
        extra = Domain(
            id=domain_id, name=CUSTOM_DOMAIN_NAME, section="finance",
            skills=tuple(Skill(id=code, name=name, domain_id=domain_id) for code, name in sorted(custom.items())),
        )
        return (*_BASE.domains, extra)

    def skills(self) -> list[Skill]:
        return [skill for domain in self.domains for skill in domain.skills]

    def skill(self, skill_id: str) -> Skill:
        for skill in self.skills():
            if skill.id == skill_id:
                return skill
        raise KeyError(skill_id)


EXAM_PACK = LivePack()
