from learndeca.sat.attempts import Attempt, AttemptStore


def a(**kw):
    base = dict(skill_id="pd", correct=True, occurred_at=1000.0, source="compass",
                question_ref="q1", student_answer="B")
    base.update(kw)
    return Attempt(**base)


def test_duplicate_attempts_are_skipped(tmp_path):
    store = AttemptStore(tmp_path / "sat.db")
    assert store.add_many([a()]) == 1
    assert store.add_many([a()]) == 0
    assert len(store.all()) == 1


def test_different_answers_are_different_attempts(tmp_path):
    store = AttemptStore(tmp_path / "sat.db")
    assert store.add_many([a(student_answer="B"), a(student_answer="C", correct=False)]) == 2


def test_round_trip_preserves_fields(tmp_path):
    store = AttemptStore(tmp_path / "sat.db")
    store.add_many([a(time_seconds=42.0, correct_answer="B")])
    got = store.all()[0]
    assert got.time_seconds == 42.0 and got.correct_answer == "B" and got.skill_id == "pd"
