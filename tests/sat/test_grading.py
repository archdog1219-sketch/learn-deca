import pytest

from deeptutor.sat.bank import BankQuestion, Choice
from deeptutor.sat.grading import grade


def grid(key: str) -> BankQuestion:
    return BankQuestion(id="g", skill_id="fm", kind="grid_in", stem_latex="$x$", key=key, source="t")


def mcq(key: str) -> BankQuestion:
    return BankQuestion(
        id="m", skill_id="fm", kind="mcq", stem_latex="$x$", key=key, source="t",
        choices=[Choice(label=c, text_latex=c) for c in "ABCD"],
    )


@pytest.mark.parametrize("answer", ["0.5", ".5", "1/2", " 1/2 ", "2/4"])
def test_grid_in_accepts_equivalent_forms_of_one_half(answer):
    assert grade(grid("1/2"), answer) is True


@pytest.mark.parametrize("answer", ["0.51", "1/3", "", "abc"])
def test_grid_in_rejects_wrong_answers(answer):
    assert grade(grid("1/2"), answer) is False


def test_negative_fraction_key_accepts_decimal():
    assert grade(grid("-3/4"), "-0.75") is True


def test_mcq_is_case_insensitive_and_exact():
    assert grade(mcq("B"), "b") is True
    assert grade(mcq("B"), "C") is False
    assert grade(mcq("B"), "") is False


def _grid(key):
    from deeptutor.sat.bank import BankQuestion

    return BankQuestion(id="g", skill_id="fm", kind="grid_in", stem_latex="x", key=key, source="t")


def test_grid_in_key_may_list_several_accepted_forms():
    from deeptutor.sat.grading import grade

    q = _grid("-13/6; -2.166; -2.167")
    assert grade(q, "-13/6") and grade(q, "-2.167") and grade(q, "−13/6") and not grade(q, "-2")
    assert grade(_grid("15.75, 63/4"), "63/4") and grade(_grid("44 or 36"), "36")


def test_thousands_separators_are_one_number_not_a_list():
    from deeptutor.sat.grading import grade

    assert grade(_grid("93,312"), "93312") and grade(_grid("93312"), "93,312") and not grade(_grid("93,312"), "93")
