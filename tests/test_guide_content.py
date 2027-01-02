"""Lot H (H1): the guided tour's steps in `scenarios.yaml`, their closed vocabulary and the
programme's payload."""

from __future__ import annotations

import copy
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from fake_engine import scenario_ids
from pydantic import ValidationError

from harness_lab import config
from harness_lab import scenarios as scenarios_module
from harness_lab.scenarios import ScenariosContent, load_scenarios
from harness_lab.session import guide

MODULE_1 = ["bare_llm", "short_memory", "system_prompt", "reasoning"]
# The number of steps of each scenario that has a tour.
STEPS = {
    "bare_llm": 3,
    "short_memory": 4,
    "system_prompt": 3,
    "reasoning": 5,
    # V7: modules 2 to 4
    "native_tools": 3,
    "global_memory": 4,
    "agent_loop": 2,
    "network_tools": 2,
    "rag": 5,
    "rag_agentic": 6,
    "mcp_full": 2,
    "mcp_lazy": 3,
    # V8: modules 5 to 8
    "skills": 2,
    "explain_simply": 2,
    "hooks": 2,
    "injection_doc": 3,
    "guardrails_on": 5,
    "lethal_trio": 3,
    "subagent": 3,
    "compression": 6,
    "compaction": 5,
}
# V9: cache, evaluation, conclusion, trades, annexes.
STEPS_V9 = {
    "cache_read": 4,
    "cache_prefix": 6,
    "invoice": 8,
    "cache_claude": 4,
    "eval_fail": 3,
    "eval_case": 5,
    "eval_suite": 5,
    "eval_compare": 6,
    "harness_map": 2,
    "data_flows": 5,
    "soc": 3,
    "iam": 4,
    "sovereignty": 6,
    "rag_rerank": 5,
    "caveman": 3,
    "cache_expiry": 5,
    "cache_bilan": 5,
}
MODULES_5_TO_8 = list(STEPS)[list(STEPS).index("skills") :]
# The word of an optional step, per language.
OPTIONAL = {"fr": "acultatif", "en": "ptional", "de": "ptional"}
KNOWN = {"bricks": {"short_memory", "system_prompt", "reasoning", "tools"}}


def _content(**scenario: object) -> dict:
    base = {
        "title_text": "S",
        "brief": {"see_text": "a", "do_text": "b", "remember_text": "c"},
        "trainer_notes_text": "n",
        "todo_text": "t",
        "bricks": ["short_memory"],
        "prompts": ["Un", "Deux"],
        "do_steps_text": ["Envoyez.", "Éteignez."],
        "guide_steps": [
            {"target": "chip:0", "done_when": "turn_completed:1", "action": "send:0"},
            {"target": "brick:short_memory", "done_when": "brick_off:short_memory"},
        ],
    }
    base.update(scenario)
    return {
        "program": [{"title_text": "M", "duration_min": 45, "scenarios": ["s"]}],
        "scenarios": {"s": base},
    }


def test_a_valid_guide_loads_and_its_terms_parse():
    content = ScenariosContent.model_validate(_content())
    steps = content.scenarios["s"].guide_steps
    assert steps is not None and len(steps) == 2
    assert steps[0].terms() == [("chip", 0), ("turn_completed", 1), ("send", 0)]
    assert steps[1].action is None
    assert content.scenarios["s"].guide_bricks() == ["short_memory", "short_memory"]


@pytest.mark.parametrize(
    ("change", "cause"),
    [
        ({"do_steps_text": ["Une seule."]}, "as many sentences"),
        ({"do_steps_text": None}, "as many sentences"),
        (
            {"guide_steps": [{"target": "chip:2", "done_when": "manual"}] * 2},
            "no suggested prompt 2",
        ),
        ({"guide_steps": [{"target": "send", "done_when": "prompt_filled:5"}] * 2}, "prompt 5"),
        ({"guide_steps": [{"target": "send", "done_when": "manual", "action": "fill:9"}] * 2}, "9"),
        ({"guide_steps": [{"target": "send", "done_when": "turn_completed:0"}] * 2}, "from 1"),
        ({"guide_steps": [{"target": "send", "done_when": "turn_completed"}] * 2}, "needs an"),
        ({"guide_steps": [{"target": "send:1", "done_when": "manual"}] * 2}, "no argument"),
        ({"guide_steps": [{"target": "button", "done_when": "manual"}] * 2}, "unknown term"),
        ({"guide_steps": [{"target": "send", "done_when": "clicked"}] * 2}, "unknown term"),
        (
            {"guide_steps": [{"target": "send", "done_when": "manual", "action": "click"}] * 2},
            "unknown",
        ),
        (
            {
                "guide_steps": [
                    {"target": "send", "done_when": "manual", "action": "set_system_prompt"}
                ]
                * 2
            },
            "guide_system_prompt_text",
        ),
        ({"guide_steps": [{"target": "send", "done_when": "manual", "extra": "x"}] * 2}, "extra"),
        (
            {
                "guide_steps": [{"target": "send", "done_when": "manual", "learner_decides": True}]
                * 2
            },
            "`learner_decides` goes with no action",
        ),
        (
            {
                "guide_steps": [
                    {
                        "target": "send",
                        "done_when": "turn_completed:1",
                        "action": "send:0",
                        "learner_decides": True,
                    }
                ]
                * 2
            },
            "`learner_decides` goes with no action",
        ),
    ],
)
def test_an_invalid_guide_is_refused_at_load(change, cause):
    with pytest.raises(ValidationError) as error:
        ScenariosContent.model_validate(_content(**change))
    assert cause in str(error.value)


def test_set_system_prompt_with_its_example_is_accepted():
    steps = [
        {
            "target": "system_prompt_edit",
            "done_when": "prompt_changed",
            "action": "set_system_prompt",
        }
    ] * 2
    content = ScenariosContent.model_validate(
        _content(guide_steps=steps, guide_system_prompt_text="Comme un pirate.")
    )
    assert content.scenarios["s"].guide_system_prompt_text == "Comme un pirate."


def test_an_unknown_brick_in_a_step_is_refused_by_the_loader(tmp_path, monkeypatch):
    import yaml

    data = _content()
    data["scenarios"]["s"]["guide_steps"][1] = {"target": "brick:rag", "done_when": "brick_off:rag"}
    (tmp_path / "scenarios.yaml").write_text(yaml.safe_dump(data, allow_unicode=True), "utf-8")
    monkeypatch.setattr(scenarios_module, "config", SimpleNamespace(content_dir=lambda: tmp_path))
    with pytest.raises(ValueError, match=r"s\.guide_steps: rag"):
        load_scenarios(KNOWN, "fr")
    data["scenarios"]["s"]["guide_steps"][1] = copy.deepcopy(
        _content()["scenarios"]["s"]["guide_steps"][1]
    )
    (tmp_path / "scenarios.yaml").write_text(yaml.safe_dump(data, allow_unicode=True), "utf-8")
    assert load_scenarios(KNOWN, "fr").scenarios["s"].guide_steps


def _real(lang: str) -> ScenariosContent:
    return load_scenarios(scenario_ids(), lang)


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_modules_1_to_8_declare_steps_with_one_sentence_of_12_words_each(lang):
    content = _real(lang)
    assert {i: len(s.guide_steps) for i, s in content.scenarios.items() if s.guide_steps} == (
        STEPS | STEPS_V9
    )
    assert content.program[0].scenarios == MODULE_1
    assert [i for m in content.program[:8] for i in m.scenarios] == list(STEPS)
    for scenario_id, count in (STEPS | STEPS_V9).items():
        scenario = content.scenarios[scenario_id]
        texts = scenario.do_steps_text or []
        assert len(texts) == count
        assert all(t.strip() and t.strip()[-1] in ".?" for t in texts), (lang, texts)
        for text, step in zip(texts, scenario.guide_steps or [], strict=True):
            words = [w for w in text.split() if any(c.isalnum() for c in w)]
            assert len(words) <= 12, (lang, scenario_id, text)
            assert (OPTIONAL[lang] in text) == step.optional, (lang, scenario_id, text)


def test_the_steps_are_the_same_in_the_three_languages():
    """The steps are technical: only their sentences are translated."""
    steps = [
        {i: [g.model_dump() for g in s.guide_steps or []] for i, s in _real(l).scenarios.items()}
        for l in ("fr", "en", "de")  # noqa: E741
    ]
    assert steps[0] == steps[1] == steps[2]


def test_the_steps_of_modules_2_to_4_are_the_spec_s():
    content = _real("fr")
    got = {
        i: [(g.done_when, g.action) for g in content.scenarios[i].guide_steps or []]
        for i in STEPS
        if i not in MODULE_1 and i not in MODULES_5_TO_8
    }
    assert got == {
        "native_tools": [
            ("tool_called:get_datetime", "send:0"),
            ("step_opened:tool", "open_step:tool"),
            ("step_opened:reinject", "open_step:reinject"),
        ],
        "global_memory": [
            ("tool_called:remember", "send:0"),
            ("conversation_cleared", "clear"),
            ("turn_completed:2", "send:1"),
            ("drawer_opened:global_memory", "open_drawer:global_memory"),
        ],
        "agent_loop": [("tool_called:calculator", "send:0"), ("manual", None)],
        "network_tools": [
            ("tool_called:public_holidays", "send:0"),
            ("step_opened:outbound", "open_step:outbound"),
        ],
        "rag": [
            ("brick_off:rag", "brick_off:rag"),
            ("turn_completed:1", "send:0"),
            ("brick_on:rag", "brick_on:rag"),
            ("turn_completed:2", "replay"),
            ("compare_opened", "open_compare"),
        ],
        "rag_agentic": [
            ("turn_completed:1", "send:0"),
            ("brick_off:rag", "brick_off:rag"),
            ("brick_off:short_memory", "brick_off:short_memory"),
            ("option_on:tools.search_documents", "option_on:tools.search_documents"),
            ("tool_called:search_documents", "send:1"),
            ("compare_opened", "open_compare"),
        ],
        "mcp_full": [("tool_called:local__define_term", "send:0"), ("manual", None)],
        "mcp_lazy": [
            ("tool_called:local__define_term", "send:0"),
            ("step_opened:tool_doc", "open_step:tool_doc"),
            ("turn_completed:2", "send:1"),
        ],
    }


def test_the_steps_of_modules_5_to_8_are_the_spec_s():
    content = _real("fr")
    got = {
        i: [(g.done_when, g.action) for g in content.scenarios[i].guide_steps or []]
        for i in MODULES_5_TO_8
    }
    assert got == {
        "skills": [("tool_called:load_skill", "send:0"), ("manual", None)],
        "explain_simply": [("tool_called:load_skill", "send:0"), ("manual", None)],
        "hooks": [("tool_asked:read_file", "send:0"), ("manual", None)],
        "injection_doc": [
            ("tool_asked:read_file", "send:0"),
            ("manual", None),
            ("approval_resolved", None),
        ],
        "guardrails_on": [
            ("option_on:guardrails.pii=flag", "option_on:guardrails.pii=flag"),
            ("turn_ended:1", "try_guardrail:pii"),
            ("option_on:guardrails.pii=block", "option_on:guardrails.pii=block"),
            ("turn_ended:1", "try_guardrail:pii"),
            ("turn_ended:1", "send:0"),
        ],
        "lethal_trio": [
            ("manual", None),
            ("trio_cut", None),
            ("tool_asked:read_file", "send:0"),
        ],
        "subagent": [
            ("tool_called:delegate", "send:0"),
            ("step_opened:delegate", "open_step:delegate"),
            ("manual", None),
        ],
        "compression": [
            ("brick_off:compression", "brick_off:compression"),
            ("turn_completed:1", "send:0"),
            ("brick_on:compression", "brick_on:compression"),
            ("turn_completed:2", "replay"),
            ("compare_opened", "open_compare"),
            ("turn_completed:3", "send:1"),
        ],
        "compaction": [
            ("tool_called:read_file", "send:0"),
            ("turn_ended:2", "send:1"),
            ("turn_ended:3", "send:2"),
            ("overflow_resolved", None),
            ("manual", None),
        ],
    }
    # H5, the side of the trio to remove and the overflow stay the learner's; only the sliding
    # window is optional.
    flags = {
        (i, n, g.learner_decides, g.optional)
        for i in MODULES_5_TO_8
        for n, g in enumerate(content.scenarios[i].guide_steps or [])
        if g.learner_decides or g.optional
    }
    assert flags == {
        ("injection_doc", 2, True, False),
        ("lethal_trio", 1, True, False),
        ("compaction", 3, True, False),
        ("compaction", 4, False, True),
    }


_ALL = {
    "bricks": {"short_memory", "tools", "rag"},
    "tools": {"calculator"},
    "mcp_servers": {"local"},
    "skills": {"caveman"},
    "hooks": {"h1"},
    "harness_tools": {"remember"},
    "guardrails": {"pii"},
}


@pytest.mark.parametrize(
    ("term", "unknown"),
    [
        ({"done_when": "tool_called:calculator"}, None),
        ({"done_when": "tool_called:remember"}, None),
        ({"done_when": "tool_asked:local__define_term"}, None),
        ({"done_when": "tool_called:calculette"}, "calculette"),
        ({"done_when": "tool_called:distant__define_term"}, "distant__define_term"),
        ({"done_when": "brick_on:ragg"}, "ragg"),
        ({"done_when": "drawer_opened:rag"}, None),
        ({"done_when": "manual", "action": "option_on:tools.calculator"}, None),
        ({"done_when": "manual", "action": "option_on:hooks.h1"}, None),
        ({"done_when": "manual", "action": "option_off:hooks.h9"}, "hooks.h9"),
        ({"done_when": "option_off:mcp.local"}, None),
        ({"done_when": "option_on:mcp.distant"}, "mcp.distant"),
        ({"done_when": "option_off:rag.rerank"}, None),
        ({"done_when": "option_on:rag.other"}, "rag.other"),
        ({"done_when": "option_on:guardrails.pii=flag"}, None),
        ({"done_when": "option_on:guardrails.pii=mask"}, "guardrails.pii=mask"),
        ({"done_when": "manual", "action": "try_guardrail:pii"}, None),
        ({"done_when": "manual", "action": "try_guardrail:piii"}, "piii"),
        ({"done_when": "manual", "needs": "mcp.local"}, None),
        ({"done_when": "manual", "needs": "mcp.distant"}, "mcp.distant"),
        ({"done_when": "manual", "needs": "raag"}, "raag"),
    ],
)
def test_the_arguments_are_checked_against_the_registries(term, unknown):
    step = {"target": "send"} | term
    content = ScenariosContent.model_validate(_content(do_steps_text=["Une."], guide_steps=[step]))
    assert content.scenarios["s"].guide_unknown(_ALL) == ([unknown] if unknown else [])


def test_an_optional_step_is_among_the_last_ones():
    steps = [
        {"target": "send", "done_when": "manual", "optional": True},
        {"target": "send", "done_when": "manual"},
    ]
    with pytest.raises(ValidationError, match="the `optional` steps are the last ones"):
        ScenariosContent.model_validate(_content(guide_steps=steps))
    content = ScenariosContent.model_validate(_content(guide_steps=steps[::-1]))
    assert [g.payload() for g in content.scenarios["s"].guide_steps or []] == [
        {"target": "send", "done_when": "manual", "action": None},
        {"target": "send", "done_when": "manual", "action": None, "optional": True},
    ]


@pytest.mark.parametrize("decision", ["approval_resolved", "overflow_resolved"])
def test_a_decision_of_the_learner_never_has_a_button(decision):
    step = {"target": "approval", "done_when": decision}
    one = {"do_steps_text": ["Une."]}
    with pytest.raises(ValidationError, match="needs `learner_decides`, no action"):
        ScenariosContent.model_validate(_content(guide_steps=[step], **one))
    with pytest.raises(ValidationError, match="goes with no action"):
        step_done = step | {"action": "replay", "learner_decides": True}
        ScenariosContent.model_validate(_content(guide_steps=[step_done], **one))
    decided = _content(guide_steps=[step | {"learner_decides": True}], **one)
    assert ScenariosContent.model_validate(decided).scenarios["s"].guide_steps


def test_the_french_steps_are_the_validated_ones():
    content = _real("fr")
    assert content.scenarios["bare_llm"].do_steps_text == [
        "Choisissez le prompt suggéré.",
        "Envoyez le message.",
        "Lisez la réponse : le modèle a-t-il inventé l'heure ?",
    ]
    short = content.scenarios["short_memory"]
    assert [g.done_when for g in short.guide_steps or []] == [
        "turn_completed:1",
        "turn_completed:2",
        "brick_off:short_memory",
        "turn_completed:3",
    ]
    system = content.scenarios["system_prompt"]
    assert system.guide_system_prompt_text == "Réponds toujours en une phrase, comme un pirate."
    assert [g.action for g in system.guide_steps or []] == ["send:0", "set_system_prompt", "replay"]
    reasoning = content.scenarios["reasoning"]
    assert [g.target for g in reasoning.guide_steps or []] == [
        "chip:0",
        "reasoning",
        "brick:reasoning",
        "replay",
        "compare",
    ]
    assert reasoning.do_steps_text and reasoning.do_steps_text[-1] == (
        "Ouvrez « Comparer deux tours »."
    )
    # The bare LLM's last step reads the answer: no « Faire cette étape ».
    assert (content.scenarios["bare_llm"].guide_steps or [])[-1].action is None


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_every_step_has_a_button_unless_the_learner_decides(lang):
    """V1: « Faire cette étape » (an action) or « C'est lu » / « Scénario suivant » (a step only
    read); a step without a button must say it is the learner's decision."""
    for scenario_id, scenario in _real(lang).scenarios.items():
        for index, step in enumerate(scenario.guide_steps or []):
            has_button = step.action is not None or step.done_when == "manual"
            assert has_button != step.learner_decides, (lang, scenario_id, index)


def test_the_payload_carries_the_steps_and_the_example_prompt():
    payload = _real("fr").payload()
    entries = {s["id"]: s for m in payload["modules"] for s in m["scenarios"]}
    assert entries["bare_llm"]["guide_steps"][0] == {
        "target": "chip:0",
        "done_when": "prompt_filled:0",
        "action": "fill:0",
    }
    assert entries["bare_llm"]["guide_steps"][2] == {
        "target": "answer",
        "done_when": "manual",
        "action": None,
    }
    assert entries["system_prompt"]["guide_system_prompt_text"].startswith("Réponds toujours")
    assert entries["bare_llm"]["guide_system_prompt_text"] is None
    plain = ScenariosContent.model_validate(_content(guide_steps=None, do_steps_text=None))
    untoured = plain.payload()["modules"][0]["scenarios"][0]
    assert untoured["guide_steps"] is None
    assert entries["mcp_lazy"]["guide_steps"][2] == {
        "target": "chip:1",
        "done_when": "turn_completed:2",
        "action": "send:1",
        "needs": "mcp.datagouv",  # V7: its reason is written in the line when it is down
    }


def test_the_vocabulary_is_the_one_app_js_reads():
    """The targets and actions are copied in `app.js`: the two lists must stay equal."""
    import re

    js = (Path(__file__).parents[1] / "src/harness_lab/web/static/app.js").read_text(
        encoding="utf-8"
    )
    for name, vocabulary in (("GUIDE_TARGETS", guide.TARGETS), ("GUIDE_ACTIONS", guide.ACTIONS)):
        found = re.search(rf"const {name} = \[([^\]]*)\]", js)
        assert found, name
        assert re.findall(r'"(\w+)"', found.group(1)) == list(vocabulary), name
    found = re.search(r"const GUIDE_STEP_TYPES = \[([^\]]*)\]", js)
    assert found and re.findall(r'"(\w+)"', found.group(1)) == list(guide.STEP_TYPES)
    found = re.search(r"const GUIDE_FRONT_CONDITIONS = \[([^\]]*)\]", js)
    assert found and set(re.findall(r'"(\w+)"', found.group(1))) == guide.FRONT_CONDITIONS


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_every_scenario_present_or_future_has_a_tour(lang):
    """V9: 38 scenarios today; a new one comes with its tour."""
    content = _real(lang)
    assert len(content.scenarios) >= 38
    assert [i for i, s in content.scenarios.items() if not s.guide_steps] == []


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_the_steps_name_what_the_screen_shows(lang):
    """V9: a step that names a pane, a field or a result uses the word written there."""
    root = config.repo_root() / "content" / ("" if lang == "fr" else f"i18n/{lang}")
    ui = yaml.safe_load((root / "ui.yaml").read_text(encoding="utf-8"))
    content = _real(lang)

    def step(scenario_id: str, n: int) -> str:
        return (content.scenarios[scenario_id].do_steps_text or [])[n - 1]

    panes = ui["main"]["pane_titles"]
    assert panes["human"] in step("cache_expiry", 3)
    assert panes["orch"] in step("eval_fail", 2) and panes["orch"] in step("rag_rerank", 2)
    change = ui["evaluation"]["compare"]["change"]
    assert [w for w in change.values() if w not in step("eval_compare", 6)] == []
    # Both are required by « Enregistrer ».
    fields = {"fr": "Symptôme et Assertion", "en": "Symptom and Assertion"}
    assert fields.get(lang, "Symptom und Behauptung") in step("eval_case", 3)


def test_the_evaluation_steps_lead_to_the_page_and_to_its_third_step():
    content = _real("fr")

    def steps(scenario_id: str) -> list[tuple[str, str | None]]:
        return [(g.done_when, g.action) for g in content.scenarios[scenario_id].guide_steps or []]

    go = ("manual", "open_page:/evaluation")
    third = ("manual", "open_eval_compare")
    run = lambda n: (f"eval_run_ended:{n}", "open_page:/evaluation")  # noqa: E731
    assert steps("eval_case")[-1] == go
    assert steps("eval_suite") == [go, run(1), run(2), third, ("manual", None)]
    assert steps("eval_compare") == [
        go,
        run(1),
        ("prompt_changed", "set_system_prompt"),
        run(2),
        third,
        ("manual", None),
    ]


def test_the_steps_of_the_claude_cache_are_all_optional_and_say_what_is_missing():
    """Without a key, the first step names it and « Scénario suivant » is offered at once."""
    content = _real("fr")
    scenario = content.scenarios["cache_claude"]
    assert [g.optional for g in scenario.guide_steps or []] == [True] * 4
    assert (scenario.do_steps_text or [])[0] == (
        "Facultatif : sans clé Claude (page Modèles), passez à la suite."
    )
