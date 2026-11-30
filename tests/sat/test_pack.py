from learndeca.sat.pack import EXAM_PACK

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


# ---- any DECA cluster ------------------------------------------------------------------------------------------

def test_a_question_from_another_cluster_gets_an_area_of_its_own_that_can_be_named():
    from learndeca.sat.pack import CUSTOM_DOMAIN_NAME, EXAM_PACK, load_custom_areas, register_area, rename_area

    before = {s.id for s in EXAM_PACK.skills()}
    assert register_area("fi") == "fi" and load_custom_areas() == {}      # a built-in area is not duplicated
    assert register_area("mp") == "mp" and register_area("MP") == "mp"      # a new code becomes an area, whatever its case
    assert register_area("m1") is None and register_area("") is None and register_area("mkt") is None   # only two-letter codes are areas
    assert {s.id for s in EXAM_PACK.skills()} == before | {"mp"}
    area = EXAM_PACK.skill("mp")
    assert area.name == "MP" and next(d for d in EXAM_PACK.domains if d.id == area.domain_id).name == CUSTOM_DOMAIN_NAME
    assert rename_area("mp", "  Market   Planning ") is True and EXAM_PACK.skill("mp").name == "Market Planning"
    assert rename_area("fi", "Something else") is False and EXAM_PACK.skill("fi").name == "Financial Analysis"   # built-in names are fixed
    assert rename_area("nope", "x") is False and rename_area("mp", "   ") is False
