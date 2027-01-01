"""Lot H (H1): the guided tour's steps in `scenarios.yaml`, their closed vocabulary and the
programme's payload."""

from __future__ import annotations

import copy
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from harness_lab import scenarios as scenarios_module
from harness_lab.scenarios import ScenariosContent, load_scenarios
from harness_lab.session import guide

MODULE_1 = ["bare_llm", "short_memory", "system_prompt", "reasoning"]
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
    from test_i18n import _known_ids

    return load_scenarios(_known_ids(), lang)


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_module_1_alone_declares_steps_with_one_sentence_each(lang):
    content = _real(lang)
    with_steps = sorted(i for i, s in content.scenarios.items() if s.guide_steps)
    assert with_steps == sorted(MODULE_1)
    assert content.program[0].scenarios == MODULE_1
    lengths = {i: len(content.scenarios[i].guide_steps or []) for i in MODULE_1}
    assert lengths == {"bare_llm": 3, "short_memory": 4, "system_prompt": 3, "reasoning": 5}
    for scenario_id in MODULE_1:
        texts = content.scenarios[scenario_id].do_steps_text or []
        assert len(texts) == lengths[scenario_id]
        assert all(t.strip() and t.strip()[-1] in ".?" for t in texts), (lang, texts)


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
        "learner_decides": False,
    }
    assert entries["bare_llm"]["guide_steps"][2] == {
        "target": "answer",
        "done_when": "manual",
        "action": None,
        "learner_decides": False,
    }
    assert entries["system_prompt"]["guide_system_prompt_text"].startswith("Réponds toujours")
    assert entries["native_tools"]["guide_steps"] is None
    assert entries["native_tools"]["guide_system_prompt_text"] is None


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
    found = re.search(r"const GUIDE_FRONT_CONDITIONS = \[([^\]]*)\]", js)
    assert found and set(re.findall(r'"(\w+)"', found.group(1))) == guide.FRONT_CONDITIONS
