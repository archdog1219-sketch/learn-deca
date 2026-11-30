"""The timed mock exam: area-weighted draw and a stored result."""

from learndeca.sat.mock import MockStore, allocate


def test_allocation_follows_the_banks_mix_and_always_adds_up():
    assert allocate({"fi": 15, "pd": 5}, 8) == {"fi": 6, "pd": 2}
    got = allocate({"a": 24, "b": 13, "c": 9, "d": 1}, 20)
    assert sum(got.values()) == 20 and got["a"] > got["b"] > got["c"] >= got.get("d", 0)


def test_allocation_never_asks_for_more_than_an_area_has_and_covers_small_banks():
    assert allocate({"fi": 3, "pd": 2}, 100) == {"fi": 3, "pd": 2}
    assert allocate({"fi": 1, "pd": 99}, 10).get("fi", 0) <= 1
    assert allocate({}, 10) == {}


def test_results_are_stored_and_listed_newest_first(tmp_path):
    store = MockStore(tmp_path / "sat.db")
    assert store.history() == []
    store.add(correct=60, n=100, seconds=3000, by_area=[{"skill_id": "fi", "name": "Financial Analysis", "correct": 15, "n": 24}])
    store.add(correct=70, n=100, seconds=2800, by_area=[])
    rows = MockStore(tmp_path / "sat.db").history()
    assert [r["correct"] for r in rows] == [70, 60] and rows[1]["by_area"][0]["skill_id"] == "fi"
    assert rows[0]["percent"] == 70 and rows[0]["seconds"] == 2800
