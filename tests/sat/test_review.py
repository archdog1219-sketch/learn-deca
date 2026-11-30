from deeptutor.sat.attempts import Attempt
from deeptutor.sat.review import open_misses


def a(ref, ok, t, source="practice"):
    return Attempt(skill_id="fi", correct=ok, occurred_at=t, source=source, question_ref=ref)


def test_a_question_stays_in_review_until_it_is_answered_right():
    got = open_misses([a("q1", False, 1), a("q2", False, 2), a("q2", True, 3), a("q3", True, 4)])
    assert got == ["q1"]


def test_missing_it_again_puts_it_back_and_the_longest_waiting_comes_first():
    got = open_misses([a("q1", False, 1), a("q2", False, 2), a("q1", True, 3), a("q1", False, 5)])
    assert got == ["q2", "q1"]


def test_mock_and_quiz_misses_count_and_attempts_without_a_question_are_ignored():
    got = open_misses([a("m1", False, 1, "mock"), a("z1", False, 2, "quiz"), a(None, False, 3)])
    assert got == ["m1", "z1"]
