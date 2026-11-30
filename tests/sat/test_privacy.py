import pytest

FAKE_KEY = "sk-" + "ant-api03-" + "abcdefghijklmnopqrstuvwxyz"  # built at runtime: a harmless made-up key

from deeptutor.sat.privacy import PRIVACY_RULE, REMOVED, StreamScrubber, scrub


@pytest.mark.parametrize("text", [
    "Your email is someone@gmail.com, anything else?",
    "It is first.last+tag@school.k12.ca.us.",
    "(janedoe@example.org)",
])
def test_email_addresses_never_get_through(text):
    out = scrub(text)
    assert "@" not in out and REMOVED in out


def test_home_folders_keys_and_phone_numbers_are_removed_but_finance_is_untouched():
    assert "janedoe" not in scrub("Saved in /Users/janedoe/Documents/x.pdf")
    assert "janedoe" not in scrub(r"C:\Users\janedoe\Desktop")
    assert FAKE_KEY not in scrub("key " + FAKE_KEY + " here")
    assert "555" not in scrub("Call (555) 123-4567 or 555-123-4567")
    keep = "Quick ratio = ($90,000 \u2212 $30,000) \u00f7 $40,000 = 1.5; margin 9.75%; revenue of 2023 was $1,250,000."
    assert scrub(keep) == keep


def test_an_email_split_across_streamed_pieces_is_still_caught_and_nothing_is_lost():
    pieces = ["Your email is jane", "doe@gm", "ail.com and that is it. Next ", "sentence continues"]
    s, out = StreamScrubber(), ""
    for p in pieces:
        out += s.feed(p)
    out += s.flush()
    assert "janedoe" not in out and "gmail" not in out and out == f"Your email is {REMOVED} and that is it. Next sentence continues"


def test_the_rule_tells_the_model_what_never_to_say():
    assert "email" in PRIVACY_RULE and "never" in PRIVACY_RULE.lower()
