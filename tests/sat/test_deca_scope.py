"""The tutor is told, on every turn, that this app is for DECA and nothing else."""

from __future__ import annotations

from learndeca.agents.loop.prompt_blocks import LoopPromptAssembler
from learndeca.sat.pack import EXAM_PACK
from learndeca.sat.scope import deca_scope

DECA_SCOPE = deca_scope()


def test_the_scope_names_the_exam_and_every_instructional_area():
    assert "DECA" in DECA_SCOPE and "Finance" in DECA_SCOPE
    for domain in EXAM_PACK.domains:
        for skill in domain.skills:
            assert skill.name in DECA_SCOPE, skill.name


def test_the_scope_says_to_stay_on_topic_and_never_to_ask_which_subject():
    low = DECA_SCOPE.lower()
    assert "only" in low and "decline" in low
    assert "never ask" in low and "subject" in low
    assert "not affiliated" in low and "brief" in low
    assert len(DECA_SCOPE) < 1600                       # it is sent on every turn, so it has to stay short


def test_every_system_prompt_carries_the_scope_right_after_the_identity():
    assembler = LoopPromptAssembler(prompts={}, language="en")

    class Ctx:  # just enough context for the opening blocks
        metadata: dict = {}
        persona_context = ""
        memory_context = ""
        learning_journal_context = ""
        sidebar_context = ""
        skills_manifest = ""
        source_manifest = ""

        class runtime:
            workspace = None

    blocks = assembler.blocks(context=Ctx(), tool_manifest="")
    names = [b.name for b in blocks]
    assert "deca_scope" in names and names.index("deca_scope") <= 4
    assert assembler.render(blocks).count("DECA") >= 3


def test_the_chat_only_mounts_the_few_tools_a_tutor_needs():
    """Every tool costs prompt tokens on every turn, and DECA's tutor needs almost none of them."""
    from learndeca.agents._shared.tool_composition import ToolMountFlags, compose_enabled_tools
    from learndeca.sat.scope import DECA_CHAT_TOOLS

    class Registry:
        def get_enabled(self, names):
            return []

    tools = compose_enabled_tools(
        registry=Registry(), requested_tools=["web_search", "brainstorm", "reason"], optional_whitelist=["web_search", "brainstorm", "reason"],
        mount_flags=ToolMountFlags(has_kb=True, has_sources=True, has_skills=True, has_memory=True, has_notebooks=True),
    )
    assert set(tools) <= set(DECA_CHAT_TOOLS)
    assert tools == []                                  # even ask_user costs about 1,400 tokens a turn, so there are none


def test_a_developer_can_get_every_tool_back(monkeypatch):
    from learndeca.agents._shared.tool_composition import ToolMountFlags, compose_enabled_tools

    class Registry:
        def get_enabled(self, names):
            return []

    monkeypatch.setenv("DECA_ALL_TOOLS", "1")
    tools = compose_enabled_tools(registry=Registry(), requested_tools=[], optional_whitelist=[], mount_flags=ToolMountFlags())
    assert "write_memory" in tools and "web_fetch" in tools


def test_no_skills_or_extended_tool_menus_are_sent():
    assembler = LoopPromptAssembler(prompts={}, language="en")

    class Ctx:
        metadata: dict = {}
        persona_context = ""
        memory_context = ""
        learning_journal_context = ""
        sidebar_context = ""
        skills_manifest = "SKILLS MENU " * 50
        source_manifest = ""

        class runtime:
            workspace = None

    names = [b.name for b in assembler.blocks(context=Ctx(), tool_manifest="", deferred_tools_manifest="EXTRA TOOLS " * 50)]
    assert "skills" not in names and "extended_tools" not in names


def test_the_whole_system_prompt_stays_small_in_learn_deca(monkeypatch):
    """The prompt is paid for on every turn. With the real chat prompts it must stay well under 2,000 tokens."""
    import yaml
    from pathlib import Path

    prompts = yaml.safe_load(Path("learndeca/agents/chat/prompts/en/agentic_chat.yaml").read_text())

    class Ctx:
        metadata: dict = {}
        persona_context = ""
        memory_context = ""
        learning_journal_context = ""
        sidebar_context = ""
        skills_manifest = "SKILLS MENU " * 100
        source_manifest = ""

        class runtime:
            workspace = None

    assembler = LoopPromptAssembler(prompts=prompts, language="en")
    lean = assembler.render(assembler.blocks(context=Ctx(), tool_manifest="- ask_user: ask the student a question"))
    monkeypatch.setenv("DECA_ALL_TOOLS", "1")
    full = assembler.render(assembler.blocks(context=Ctx(), tool_manifest=""))
    assert len(lean) / 4 < 850, len(lean) / 4  # includes the short privacy rule
    assert len(lean) < 0.6 * len(full)
    assert "DECA" in lean
