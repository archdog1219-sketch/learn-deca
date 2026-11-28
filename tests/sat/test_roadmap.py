"""The mastery roadmap: skills -> checkpoints -> area test, per area, in code (no model)."""

from deeptutor.sat.attempts import Attempt
from deeptutor.sat.mastery import (
    CHECKPOINT_PASS,
    GROUP,
    SKILL_NEEDED,
    SKILL_WINDOW,
    TEST_PASS,
    MasteryStore,
    compute_roadmap,
    course_percent,
    current_area,
    quiz_spec,
    track_domains,
)
from deeptutor.sat.pack import EXAM_PACK

ALG = [s.id for s in EXAM_PACK.domains[0].skills]   # Finance Essentials: 5 skills
assert EXAM_PACK.domains[0].id == "finance-essentials" and len(ALG) == 5


def att(skill, correct, t):
    return Attempt(skill_id=skill, correct=correct, occurred_at=float(t), source="t", question_ref=f"{skill}{t}")


def run(skill, right, total, t0=0):
    return [att(skill, i < right, t0 + i) for i in range(total)]


def areas(attempts=(), skipped=(), passed=()):
    return {a.domain_id: a for a in compute_roadmap(list(attempts), EXAM_PACK, set(skipped), set(passed))}


def test_every_domain_is_listed_and_untouched_ones_are_new():
    out = areas()
    assert set(out) == {d.id for d in EXAM_PACK.domains}
    assert all(a.status == "new" and a.current_skill == a.skills[0].skill_id for a in out.values())


def test_a_skill_is_done_at_four_of_its_last_five_and_not_before_five_answers():
    assert (SKILL_NEEDED, SKILL_WINDOW) == (4, 5)
    done = areas(run(ALG[0], 4, 5))["finance-essentials"].skills[0]
    assert (done.status, done.recent_correct, done.recent_n) == ("done", 4, 5)
    assert areas(run(ALG[0], 3, 5))["finance-essentials"].skills[0].status == "learning"
    assert areas(run(ALG[0], 4, 4))["finance-essentials"].skills[0].status == "learning"   # too few answers to call it done


def test_only_the_last_five_answers_of_a_skill_count():
    attempts = run(ALG[0], 0, 20) + run(ALG[0], 5, 5, t0=100)
    assert areas(attempts)["finance-essentials"].skills[0].status == "done"


def test_the_current_skill_is_the_first_one_not_done():
    attempts = run(ALG[0], 5, 5) + run(ALG[1], 1, 2, t0=50)
    a = areas(attempts)["finance-essentials"]
    assert a.current_skill == ALG[1] and a.status == "learning"


def test_checkpoints_follow_each_full_group_of_skills_and_the_area_test_comes_last():
    assert GROUP == 3
    items = areas()["finance-essentials"].items            # 5 skills: S S S ⚡ S S ★
    assert [i.kind for i in items] == ["skill"] * 3 + ["checkpoint"] + ["skill"] * 2 + ["test"]
    foundations = areas()["business-foundations"].items     # 11 skills: three checkpoints
    assert [i.kind for i in foundations].count("checkpoint") == 3 and foundations[-1].kind == "test"
    assert [i.kind for i in foundations][:4] == ["skill", "skill", "skill", "checkpoint"]


def test_a_checkpoint_is_ready_once_its_group_is_done_and_passed_when_passed():
    cp = lambda a: next(i for i in a.items if i.kind == "checkpoint")   # noqa: E731
    assert cp(areas()["finance-essentials"]).status == "locked"
    group_done = sum((run(s, 5, 5, t0=i * 10) for i, s in enumerate(ALG[:3])), [])
    out = areas(group_done)["finance-essentials"]
    assert cp(out).status == "ready" and cp(out).quiz_id == "finance-essentials:cp1"
    assert cp(areas(group_done, passed={"finance-essentials:cp1"})["finance-essentials"]).status == "passed"


def test_all_skills_done_makes_the_area_quiz_ready_but_only_the_test_masters_it():
    everything = sum((run(s, 5, 5, t0=i * 10) for i, s in enumerate(ALG)), [])
    a = areas(everything)["finance-essentials"]
    assert a.status == "quiz_ready" and a.items[-1].status == "ready" and a.items[-1].quiz_id == "finance-essentials:test"
    assert areas(everything, passed={"finance-essentials:test"})["finance-essentials"].status == "mastered"


def test_passing_the_area_test_masters_it_even_without_practice_history():
    assert areas(passed={"finance-essentials:test"})["finance-essentials"].status == "mastered"


def test_skipping_an_open_area_marks_it_skipped_but_never_hides_a_pass():
    assert areas(skipped={"finance-essentials"})["finance-essentials"].status == "skipped"
    assert areas(skipped={"finance-essentials"}, passed={"finance-essentials:test"})["finance-essentials"].status == "mastered"


def test_tracks_list_finance_core_or_both_with_finance_first():
    assert [d.id for d in track_domains(EXAM_PACK, "finance")] == ["finance-essentials"]
    assert [d.id for d in track_domains(EXAM_PACK, "core")] == ["business-foundations"]
    assert [d.id for d in track_domains(EXAM_PACK, "mixed")] == ["finance-essentials", "business-foundations"]


def test_current_area_is_the_first_open_one_in_track_order_and_none_when_all_are_closed():
    order = track_domains(EXAM_PACK, "mixed")
    assert current_area(compute_roadmap([], EXAM_PACK, set(), set()), order).domain_id == "finance-essentials"
    assert current_area(compute_roadmap([], EXAM_PACK, {"finance-essentials"}, set()), order).domain_id == "business-foundations"
    assert current_area(compute_roadmap([], EXAM_PACK, {d.id for d in order}, set()), order) is None
    assert current_area(compute_roadmap([], EXAM_PACK, set(), {f"{d.id}:test" for d in order}), order) is None


def test_course_percent_counts_done_skills_in_the_track_and_full_credit_for_passed_areas():
    order = track_domains(EXAM_PACK, "mixed")             # 5 + 11 = 16 skills
    assert course_percent(compute_roadmap([], EXAM_PACK, set(), set()), order) == 0
    one = compute_roadmap(run(ALG[0], 5, 5), EXAM_PACK, set(), set())
    assert course_percent(one, order) == round(100 * 1 / 16)
    full = compute_roadmap([], EXAM_PACK, set(), {f"{d.id}:test" for d in order})
    assert course_percent(full, order) == 100


def test_quiz_specs_are_hard_heavy_and_cover_the_right_skills():
    t = quiz_spec(EXAM_PACK, "finance-essentials:test")
    assert t.skill_ids == ALG and t.n == 10 and t.pass_needed == TEST_PASS == 8 and t.hard >= 6
    c = quiz_spec(EXAM_PACK, "finance-essentials:cp1")
    assert c.skill_ids == ALG[:3] and c.n == 5 and c.pass_needed == CHECKPOINT_PASS == 4 and c.hard >= 3
    assert quiz_spec(EXAM_PACK, "finance-essentials:cp9") is None and quiz_spec(EXAM_PACK, "nope:test") is None
    assert quiz_spec(EXAM_PACK, "finance-essentials:cp2") is None      # only one full group of three precedes the last two skills


def test_quiz_passes_are_remembered_and_a_worse_retry_never_unpasses(tmp_path):
    store = MasteryStore(tmp_path / "sat.db")
    assert store.passed() == set()
    store.record_quiz("finance-essentials:test", correct=6, n=10, needed=8)      # failed
    assert store.passed() == set()
    store.record_quiz("finance-essentials:test", correct=9, n=10, needed=8)      # passed
    store.record_quiz("finance-essentials:test", correct=2, n=10, needed=8)      # a later bad try
    assert store.passed() == {"finance-essentials:test"}
    assert MasteryStore(tmp_path / "sat.db").passed() == {"finance-essentials:test"}      # survives a restart
    store.skip("advanced-math")
    assert store.skipped() == {"advanced-math"}
