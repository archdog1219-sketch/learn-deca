import pytest

from learndeca.sat.bank import BankQuestion, Choice
from learndeca.sat.explain import SYSTEM, ExplanationService
from learndeca.sat.llm import Completion
from learndeca.sat.style import DEFAULT_STYLE, STYLES, style_system


class Recorder:
    def __init__(self):
        self.systems = []

    async def __call__(self, task, system, messages, **kw):
        self.systems.append(system)
        return Completion(text=f"explained {len(self.systems)}", model="haiku", input_tokens=1, output_tokens=1)


@pytest.fixture
def q():
    return BankQuestion(id="q1", skill_id="fm", kind="mcq", stem_latex="Solve $x+1=2$.", key="B",
                        source="t", choices=[Choice(label=c, text_latex=c) for c in "ABCD"])


def test_four_styles_with_distinct_instructions_and_a_default():
    assert set(STYLES) == {"coach", "teacher", "buddy", "strict"} and DEFAULT_STYLE in STYLES
    assert len({style_system(s) for s in STYLES}) == 4


def test_unknown_style_falls_back_to_the_default():
    assert style_system("pirate") == style_system(DEFAULT_STYLE)


def test_the_base_rules_survive_every_style():
    for s in STYLES:
        assert "LaTeX" in style_system(s) and SYSTEM.split(".")[0] in style_system(s)


@pytest.mark.asyncio
async def test_style_reaches_the_model_and_is_part_of_the_cache_key(tmp_path, q):
    llm = Recorder()
    svc = ExplanationService(tmp_path / "sat.db", llm=llm)
    a = await svc.explain(q, "A", style="buddy")
    b = await svc.explain(q, "A", style="strict")
    again = await svc.explain(q, "A", style="buddy")
    assert a.text != b.text and again.cached and len(llm.systems) == 2
    assert llm.systems[0] != llm.systems[1]
