from deeptutor.sat.pack import EXAM_PACK

FINANCE = ["Financial Analysis", "Financial-Information Management", "Risk Management", "Economics", "Business Law"]


def test_the_pack_has_a_finance_group_and_a_business_foundations_group():
    assert [d.name for d in EXAM_PACK.domains] == ["Finance Essentials", "Business Foundations"]
    assert [s.name for s in EXAM_PACK.domains[0].skills] == FINANCE
    assert {d.section for d in EXAM_PACK.domains} == {"finance", "core"}


def test_areas_are_identified_by_their_deca_code_and_there_is_a_catch_all():
    ids = [s.id for s in EXAM_PACK.skills()]
    assert len(ids) == len(set(ids)) == 16
    assert {"fi", "fm", "rm", "pd", "ei", "other"} <= set(ids)


def test_every_skill_resolves_to_its_domain():
    domain_ids = {d.id for d in EXAM_PACK.domains}
    for skill in EXAM_PACK.skills():
        assert skill.domain_id in domain_ids
        assert EXAM_PACK.skill(skill.id) == skill


def test_unknown_skill_raises_key_error():
    import pytest

    with pytest.raises(KeyError):
        EXAM_PACK.skill("not-a-skill")
