import pytest

from learndeca.sat.bank import BankQuestion, BankStore
from learndeca.sat.diagnostic import build_diagnostic
from learndeca.sat.pack import EXAM_PACK
from learndeca.sat.skillmap import SkillState


def make(skill_id, n):
    return BankQuestion(id=f"{skill_id}-{n}", skill_id=skill_id, kind="grid_in", stem_latex="$x$", key="1", source="t")


@pytest.fixture
def full_bank(tmp_path):
    store = BankStore(tmp_path / "sat.db", EXAM_PACK)
    store.add_many([make(s.id, n) for s in EXAM_PACK.skills() for n in range(3)])
    return store


def blank_map(overrides=None):
    smap = {s.id: SkillState(s.id, 0.5, 0.0, 0) for s in EXAM_PACK.skills()}
    smap.update(overrides or {})
    return smap


def test_12_questions_cover_every_domain_at_least_twice(full_bank):
    diag = build_diagnostic(full_bank, EXAM_PACK, blank_map(), n=12)
    assert len(diag.questions) == 12 and diag.missing_skills == []
    domain_of = {s.id: s.domain_id for s in EXAM_PACK.skills()}
    counts = {}
    for q in diag.questions:
        counts[domain_of[q.skill_id]] = counts.get(domain_of[q.skill_id], 0) + 1
    assert set(counts) == {d.id for d in EXAM_PACK.domains} and min(counts.values()) >= 2


def test_20_questions_include_every_skill_and_extras_go_to_low_confidence(full_bank):
    smap = blank_map({s.id: SkillState(s.id, 0.9, 0.9, 20) for s in EXAM_PACK.skills()})
    smap["pd"] = SkillState("pd", 0.5, 0.0, 0)
    diag = build_diagnostic(full_bank, EXAM_PACK, smap, n=20)
    skills = [q.skill_id for q in diag.questions]
    assert set(skills) == {s.id for s in EXAM_PACK.skills()}
    assert skills.count("pd") == 2


def test_no_duplicate_questions(full_bank):
    diag = build_diagnostic(full_bank, EXAM_PACK, blank_map(), n=40)
    ids = [q.id for q in diag.questions]
    assert len(ids) == len(set(ids))


def test_a_skill_missing_from_the_bank_is_reported_not_fatal(tmp_path):
    store = BankStore(tmp_path / "sat.db", EXAM_PACK)
    store.add_many([make(s.id, 0) for s in EXAM_PACK.skills() if s.id != "pd"])
    diag = build_diagnostic(store, EXAM_PACK, blank_map(), n=16)
    assert diag.missing_skills == ["pd"] and len(diag.questions) == 15
