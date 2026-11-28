import pytest

from deeptutor.sat.mathlint import lint_math


def test_already_delimited_math_is_untouched():
    r = lint_math("Solve $x^2 = 4$.")
    assert r.text == "Solve $x^2 = 4$." and not r.fixed and not r.needs_rewrite and r.issues == []


def test_bare_exponent_equation_is_wrapped():
    r = lint_math("Let x^2 + 3x = 10.")
    assert "$x^2 + 3x = 10$" in r.text and r.fixed


def test_asterisk_multiplication_needs_a_rewrite():
    r = lint_math("(x*2x)^2 = y")
    assert r.needs_rewrite and any("*" in issue for issue in r.issues)


def test_sqrt_call_becomes_latex():
    r = lint_math("sqrt(16) = 4")
    assert r.text == r"$\sqrt{16} = 4$" and r.fixed


def test_dollar_amounts_are_not_math():
    r = lint_math("It costs $5 and $10.")
    assert r.text == "It costs $5 and $10." and not r.needs_rewrite


def test_code_is_left_alone():
    text = "Use:\n```python\nz = a*b^2\n```\nand `x^2` inline."
    assert lint_math(text).text == text


def test_markdown_bold_and_bullets_are_left_alone():
    text = "**Key idea**\n* first point\n* second point"
    r = lint_math(text)
    assert r.text == text and not r.needs_rewrite


def test_spaced_multiplication_in_prose_is_never_left_raw():
    r = lint_math("Then 2 * 3 = 6.")
    assert (r"\cdot" in r.text and "$" in r.text) or r.needs_rewrite


@pytest.mark.parametrize(
    "text",
    ["Solve $x^2 = 4$.", "Let x^2 + 3x = 10.", "(x*2x)^2 = y", "sqrt(16) = 4",
     "It costs $5 and $10.", "Then 2 * 3 = 6.", "**bold** text"],
)
def test_linting_is_idempotent(text):
    once = lint_math(text).text
    assert lint_math(once).text == once
