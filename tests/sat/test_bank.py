import pytest

from deeptutor.sat.bank import BankQuestion, BankStore, Choice
from deeptutor.sat.pack import EXAM_PACK


def q(qid="q1", skill="fm", kind="mcq", key="A", choices=True):
    return BankQuestion(
        id=qid, skill_id=skill, kind=kind, stem_latex="Solve $x+1=2$.", key=key, source="test",
        choices=[Choice(label=c, text_latex=c) for c in "ABCD"] if choices else None,
    )


@pytest.fixture
def store(tmp_path):
    return BankStore(tmp_path / "sat.db", EXAM_PACK)


def test_add_many_inserts_and_is_idempotent(store):
    assert store.add_many([q("a"), q("b")]) == 2
    assert store.add_many([q("a")]) == 0
    assert store.get("a").stem_latex == "Solve $x+1=2$."


@pytest.mark.parametrize(
    "bad",
    [q(key=""), q(skill="not-a-skill"), q(choices=False)],
    ids=["no-key", "unknown-skill", "mcq-without-choices"],
)
def test_add_many_rejects_unusable_questions(store, bad):
    with pytest.raises(ValueError):
        store.add_many([bad])
    assert store.counts_by_skill() == {}


def test_pick_respects_exclude_and_n(store):
    store.add_many([q("a"), q("b"), q("c")])
    picked = store.pick(["fm"], exclude={"a"}, n=1)
    assert len(picked) == 1 and picked[0].id in {"b", "c"}


def test_counts_by_skill(store):
    store.add_many([q("a"), q("b", skill="pd")])
    assert store.counts_by_skill() == {"fm": 1, "pd": 1}


def test_sat_db_path_is_inside_the_user_root():
    from deeptutor.sat.db import sat_db_path

    assert sat_db_path().name == "sat.db"


def test_a_mock_draws_only_official_questions(tmp_path):
    from deeptutor.sat.bank import BankStore
    from deeptutor.sat.pack import EXAM_PACK

    skill = EXAM_PACK.skills()[0].id
    bank = BankStore(tmp_path / "t.db", EXAM_PACK)
    mk = lambda i, gen: BankQuestion(id=i, skill_id=skill, kind="mcq", stem_latex="s", choices=[Choice(label=c, text_latex=c) for c in "ABCD"], key="A", source="t", generated=gen)
    bank.add_many([mk("off1", False), mk("ai1", True), mk("ai2", True)])
    assert bank.counts_by_skill(official_only=True) == {skill: 1} and bank.counts_by_skill() == {skill: 3}
    assert {q.id for q in bank.pick([skill], exclude=set(), n=5, official_only=True)} == {"off1"}
    assert len(bank.pick([skill], exclude=set(), n=5)) == 3


def test_browsing_the_bank_by_area_source_and_words(tmp_path):
    from deeptutor.sat.bank import BankStore
    from deeptutor.sat.pack import EXAM_PACK

    a, b = EXAM_PACK.skills()[0].id, EXAM_PACK.skills()[1].id
    bank = BankStore(tmp_path / "t.db", EXAM_PACK)

    def mk(i, skill, stem, gen=False):
        return BankQuestion(id=i, skill_id=skill, kind="mcq", stem_latex=stem, choices=[Choice(label=c, text_latex=c) for c in "ABCD"], key="A", source="t", generated=gen)

    bank.add_many([mk("q1", a, "What is the quick ratio?"), mk("q2", a, "Define 100% of margin", True), mk("q3", b, "Current ratio basics")])
    items, total = bank.browse()
    assert total == 3 and [x.id for x in items] == ["q3", "q2", "q1"]
    assert [x.id for x in bank.browse(skill_id=a)[0]] == ["q2", "q1"]
    assert [x.id for x in bank.browse(source="ai")[0]] == ["q2"] and bank.browse(source="official")[1] == 2
    assert [x.id for x in bank.browse(text="RATIO")[0]] == ["q3", "q1"]
    assert [x.id for x in bank.browse(text="100%")[0]] == ["q2"] and bank.browse(text="%")[1] == 1
    assert len(bank.browse(limit=1, offset=1)[0]) == 1 and bank.browse(limit=1, offset=1)[1] == 3
