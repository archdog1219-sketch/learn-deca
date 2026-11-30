import pytest

from learndeca.sat.attempts import Attempt, AttemptStore
from learndeca.sat.mistakes import REASONS, MistakeStore
from learndeca.sat.pack import EXAM_PACK


@pytest.fixture
def stores(tmp_path):
    db = tmp_path / "sat.db"
    return AttemptStore(db), MistakeStore(db, EXAM_PACK)


def miss(store, skill, ref):
    a = Attempt(skill_id=skill, correct=False, occurred_at=1.0, source="practice", question_ref=ref)
    store.add_many([a])
    return a.dedupe_key


def test_reasons_are_a_closed_set():
    assert set(REASONS) == {"misread", "careless", "concept", "time", "guess"}


def test_tag_then_retag_keeps_one_reason_per_attempt(stores):
    attempts, mistakes = stores
    key = miss(attempts, "fm", "q1")
    mistakes.tag(key, "misread")
    mistakes.tag(key, "concept")
    assert mistakes.summary()["by_reason"] == {"concept": 1}


def test_unknown_reason_and_unknown_attempt_are_rejected(stores):
    attempts, mistakes = stores
    key = miss(attempts, "fm", "q1")
    with pytest.raises(ValueError):
        mistakes.tag(key, "bored")
    with pytest.raises(KeyError):
        mistakes.tag("nope", "misread")


def test_summary_groups_by_reason_and_by_domain_and_counts_untagged_misses(stores):
    attempts, mistakes = stores
    a = miss(attempts, "fm", "q1")          # Finance Essentials
    b = miss(attempts, "pd", "q2")       # Business Foundations
    miss(attempts, "co", "q3")                       # never tagged
    mistakes.tag(a, "careless")
    mistakes.tag(b, "careless")
    s = mistakes.summary()
    assert s["by_reason"] == {"careless": 2}
    assert s["by_domain"] == {"Finance Essentials": {"careless": 1}, "Business Foundations": {"careless": 1}}
    assert s["untagged"] == 1
