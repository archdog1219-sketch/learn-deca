"""Reading a DECA sample exam PDF (questions, then a descriptive key) in code, with no model."""

from __future__ import annotations

from learndeca.sat.bank import BankStore
from learndeca.sat.deca_exam import import_deca_exam, is_deca_exam, parse_deca_pages
from learndeca.sat.pack import EXAM_PACK
from tests.sat.pdfutil import make_pdf

COVER = ("These test questions were developed by the MBA Research Center. Items have been randomly selected from "
         "the Test-Item Bank.\nSAMPLE\nEXAM\nFINANCE CAREER CLUSTER")
FOOT = "Copyright © 2026 by MBA Research and Curriculum Center®, Columbus, Ohio"

Q_PAGE_1 = f"""Test 1324 FINANCE EXAM 1
{FOOT}
1. A business has added automation to its assembly line process. This addition is most likely an example of
A. invention.
B. creativity.
C. innovation.
D. problem-solving.
2. The reason why a business prepares a balance sheet is to determine its
A. average cash flow.
B. estimated annual income.
C. current financial situation.
D. future sales goal."""
Q_PAGE_2 = f"""Test 1324 FINANCE EXAM 2
{FOOT}
3. Gabriel earned $1,200 and puts 25% of it, or _____, into savings. This is an example of which step for
maintaining a positive attitude:
A. Look good.
B. Think positively, even when a
project seems too big.
C. Have a sense of humor.
D. Surround yourself with positive people."""
K_PAGE_1 = f"""Test 1324 FINANCE EXAM—KEY 1
{FOOT}
1. C
Innovation. Innovation is the development of something new, such as a new product, method, strategy, or
process. An invention involves creating something entirely new.
SOURCE: PD:126 Explain the need for innovation skills
SOURCE: LAP-PD-126—Ideas in Action (Innovation Skills)
2. C
Current financial situation. A balance sheet is a financial statement that captures the financial condition of the
business at that particular moment.
SOURCE: FI:093 Explain the nature of balance sheets
SOURCE: LAP-FI-093—The Right Balance (The Nature of Balance Sheets)"""
K_PAGE_2 = f"""Test 1324 FINANCE EXAM—KEY 2
{FOOT}
3. B
Think positively. Thinking positively means
turning a setback into a chance to learn.
SOURCE: ZZ:016 Discuss non-traditional uses for financial information (e.g., lean, sustainability reporting,
etc.)
SOURCE: Smith, J. (2024). Retrieved from https://example.com"""
PAGES = [COVER, Q_PAGE_1, Q_PAGE_2, K_PAGE_1, K_PAGE_2]


def by_number(qs):
    return {i + 1: q for i, q in enumerate(qs)}


def test_questions_choices_keys_and_indicators_are_read_with_wrapped_lines_joined():
    result = parse_deca_pages(PAGES, source_name="sample.pdf")
    assert result.problems == [] and len(result.questions) == 3
    q = by_number(result.questions)
    assert q[1].stem_latex.startswith("A business has added automation") and q[1].stem_latex.endswith("an example of")
    assert [c.label for c in q[1].choices] == ["A", "B", "C", "D"] and q[1].choices[2].text_latex == "innovation."
    assert q[1].key == "C" and q[2].key == "C" and q[3].key == "B"
    assert q[1].skill_id == "pd" and q[2].skill_id == "fi"
    assert q[2].indicator == "FI:093 Explain the nature of balance sheets"
    assert q[1].rationale_text.startswith("Innovation. Innovation is the development of something new")
    assert "SOURCE" not in q[1].rationale_text
    assert q[1].kind == "mcq" and q[1].difficulty is None and q[1].generated is False


def test_wrapped_choices_and_wrapped_indicators_are_joined_and_page_furniture_is_dropped():
    q = by_number(parse_deca_pages(PAGES, source_name="s.pdf").questions)[3]
    assert q.choices[1].text_latex == "Think positively, even when a project seems too big."
    assert q.indicator == "ZZ:016 Discuss non-traditional uses for financial information (e.g., lean, sustainability reporting, etc.)"
    for text in (q.stem_latex, q.rationale_text, *[c.text_latex for c in q.choices]):
        assert "Copyright" not in text and "FINANCE EXAM" not in text


def test_dollar_signs_and_blanks_are_escaped_so_they_do_not_become_math_or_markdown():
    q = by_number(parse_deca_pages(PAGES, source_name="s.pdf").questions)[3]
    assert "\\$1,200" in q.stem_latex and "\\_\\_\\_\\_\\_" in q.stem_latex


def test_an_area_code_we_do_not_know_becomes_an_area_of_its_own():
    assert by_number(parse_deca_pages(PAGES, source_name="s.pdf").questions)[3].skill_id == "zz"


def test_ids_are_stable_across_reads_and_differ_between_questions():
    a = parse_deca_pages(PAGES, source_name="s.pdf").questions
    b = parse_deca_pages(PAGES, source_name="other-name.pdf").questions
    assert [x.id for x in a] == [x.id for x in b] and len({x.id for x in a}) == 3


def test_source_names_the_test_number():
    assert "1324" in parse_deca_pages(PAGES, source_name="s.pdf").questions[0].source


def test_a_question_without_a_key_is_skipped_and_reported():
    pages = PAGES[:4] + [f"Test 1324 FINANCE EXAM—KEY 2\n{FOOT}\n"]
    result = parse_deca_pages(pages, source_name="s.pdf")
    assert len(result.questions) == 2 and any("3" in p and "key" in p.lower() for p in result.problems)


def test_a_question_with_fewer_than_four_choices_is_skipped_and_reported():
    broken = Q_PAGE_2.replace("D. Surround yourself with positive people.", "")
    result = parse_deca_pages([COVER, Q_PAGE_1, broken, K_PAGE_1, K_PAGE_2], source_name="s.pdf")
    assert len(result.questions) == 2 and any("3" in p and "choices" in p for p in result.problems)


def test_a_file_without_a_key_section_is_not_a_deca_exam_and_yields_nothing():
    result = parse_deca_pages([COVER, Q_PAGE_1], source_name="s.pdf")
    assert result.questions == [] and result.problems


def test_is_deca_exam_recognises_the_layout_and_nothing_else(tmp_path):
    assert is_deca_exam(make_pdf(tmp_path / "deca.pdf", PAGES))
    assert not is_deca_exam(make_pdf(tmp_path / "other.pdf", ["Chapter 1\nSome textbook page about finance.", "More."]))
    assert not is_deca_exam(tmp_path / "missing.pdf")


def test_import_reads_a_real_pdf_into_the_bank_and_reports_progress(tmp_path):
    pdf = make_pdf(tmp_path / "deca.pdf", PAGES)
    store = BankStore(tmp_path / "sat.db", EXAM_PACK)
    seen = []
    result = import_deca_exam(pdf, store, progress=lambda done, total, added: seen.append((done, total, added)))
    assert result.added == 3 and result.problems == []
    assert seen and seen[-1][2] == 3
    assert store.counts_by_skill() == {"pd": 1, "fi": 1, "zz": 1}
    got = store.get(result.question_ids[1])
    assert got.indicator == "FI:093 Explain the nature of balance sheets" and got.key == "C"


def test_importing_the_same_exam_twice_adds_nothing_new(tmp_path):
    pdf = make_pdf(tmp_path / "deca.pdf", PAGES)
    store = BankStore(tmp_path / "sat.db", EXAM_PACK)
    assert import_deca_exam(pdf, store).added == 3
    assert import_deca_exam(pdf, store).added == 0
    assert sum(store.counts_by_skill().values()) == 3


def test_a_sample_exam_for_another_cluster_files_its_questions_under_new_areas():
    from learndeca.sat.pack import EXAM_PACK

    q = by_number(parse_deca_pages(PAGES, source_name="s.pdf").questions)[3]
    assert q.skill_id == "zz" and EXAM_PACK.skill("zz").name == "ZZ"   # not "other": the area exists now and can be renamed
