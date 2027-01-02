"""V1.4 story 2: the harness map. Every brick declares its subsystem and roles in the
registry; the labels of the 7 subsystems and of the roles exist in fr, en and de."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from fake_engine import FakeEngine, booted_session
from pydantic import ValidationError

from harness_lab import glossary, ui_texts
from harness_lab.bricks.contract import SUBSYSTEMS, BrickDeclaration, Component
from harness_lab.bricks.registry import BRICKS
from harness_lab.trace.catalog import BrickState
from harness_lab.trace.journal import get_journal

LANGS = ["fr", "en", "de"]
STATIC = Path(__file__).resolve().parents[1] / "src" / "harness_lab" / "web" / "static"
ROLE_KEYS = ["guide", "sensor_computed", "sensor_inferred", "capability"]


def _component(brick_id: str) -> Component:
    return Component(id=f"{brick_id}.x", kind="fake", hosting="local_process")


def _declare(**kwargs) -> BrickDeclaration:
    return BrickDeclaration(
        id="b", category="harness", group="acts", components=[_component("b")], **kwargs
    )


@pytest.mark.parametrize("brick", BRICKS, ids=lambda b: b.id)
def test_every_brick_has_a_valid_subsystem_and_roles(brick):
    assert brick.subsystem in SUBSYSTEMS
    assert set(brick.roles) <= {"guide", "sensor"}
    assert ("sensor" in brick.roles) == (brick.sensor_kind in {"computed", "inferred"})


def test_the_placement_follows_the_map_of_the_harness():
    placed = {b.id: (b.subsystem, tuple(b.roles), b.sensor_kind) for b in BRICKS}
    assert placed["hooks"] == ("extensibility", ("guide", "sensor"), "computed")
    assert placed["guardrails"] == ("security", ("sensor",), "inferred")
    assert placed["system_prompt"] == ("memory", ("guide",), None)
    assert placed["reasoning"][0] == "llm" and placed["subagent"][0] == "orchestration"
    assert placed["tools"][0] == "tools" and placed["skills"][0] == "extensibility"


def test_a_sensor_needs_its_kind_and_a_kind_needs_the_sensor_role():
    with pytest.raises(ValidationError, match="sensor_kind"):
        _declare(subsystem="security", roles=["sensor"])
    with pytest.raises(ValidationError, match="sensor_kind"):
        _declare(subsystem="security", roles=["guide"], sensor_kind="computed")
    with pytest.raises(ValidationError):
        _declare(subsystem="nowhere")
    assert _declare(subsystem="security", roles=["sensor"], sensor_kind="inferred")


@pytest.mark.parametrize("lang", LANGS)
def test_every_subsystem_and_role_has_a_label_in_each_language(lang):
    texts = ui_texts.load_ui_texts(lang)["main"]["harness_map"]
    for subsystem in SUBSYSTEMS:
        assert texts["subsystems"][subsystem].strip(), (lang, subsystem)
    for role in ROLE_KEYS:
        assert texts["roles"][role].strip(), (lang, role)
    for subsystem in ("loop", "llm", "orchestration"):  # filled by the harness core
        assert texts["core"][subsystem].strip(), (lang, subsystem)
    assert "2609.00006" in texts["source_arxiv"] and "Böckeler" in texts["source_fowler"]


def test_the_paper_labels_are_the_translations_of_the_subsystems():
    en = ui_texts.load_ui_texts("en")["main"]["harness_map"]["subsystems"]
    assert en["tools"] == "Tools & actions" and en["security"] == "Safety & permissions"
    fr = ui_texts.load_ui_texts("fr")["main"]["harness_map"]["subsystems"]
    assert fr["tools"] == "Outils et actions" and fr["security"] == "Sécurité et permissions"
    de = ui_texts.load_ui_texts("de")["main"]["harness_map"]["subsystems"]
    assert de["tools"] == "Werkzeuge und Aktionen"
    assert de["security"] == "Sicherheit und Berechtigungen"


def test_bricks_changed_carries_the_placement_of_every_brick():
    session = booted_session(FakeEngine())
    mark = get_journal().last_seq()
    session.set_brick("short_memory", True)
    payload = [e.payload for e in get_journal().events_since(mark) if e.kind == "bricks_changed"][
        -1
    ]
    states = [BrickState(**b) for b in payload["bricks"]]
    assert {s.id for s in states} == {b.id for b in BRICKS}
    by_id = {s.id: s for s in states}
    assert by_id["hooks"].roles == ["guide", "sensor"] and by_id["hooks"].sensor_kind == "computed"
    assert all(s.subsystem in SUBSYSTEMS for s in states)


# ---------- K7: the map fills up ----------


def _bricks_payload(session) -> dict[str, dict]:
    mark = get_journal().last_seq()
    session.set_brick("short_memory", True)
    payload = [e.payload for e in get_journal().events_since(mark) if e.kind == "bricks_changed"][
        -1
    ]
    return {b["id"]: b for b in payload["bricks"]}


def _modules_done_emitted(session, done: list[str], journey: str = "full") -> list[int]:
    mark = get_journal().last_seq()
    session.restore_progress(journey, done)
    return [
        e.payload["modules_done"]
        for e in get_journal().events_since(mark)
        if e.kind == "scenario_changed"
    ][-1]


def test_first_module_is_the_first_module_of_the_programme_that_turns_the_brick_on():
    session = booted_session(FakeEngine())
    first = {k: b["first_module"] for k, b in _bricks_payload(session).items()}
    assert first["short_memory"] == 1 and first["system_prompt"] == 1 and first["reasoning"] == 1
    assert first["tools"] == 2 and first["global_memory"] == 2
    assert first["rag"] == 3 and first["mcp"] == 4
    assert first["skills"] == 5 and first["hooks"] == 5
    assert first["guardrails"] == 6 and first["subagent"] == 7 and first["compression"] == 8
    assert set(first) == {b.id for b in BRICKS}
    assert all(isinstance(v, int) and 1 <= v <= 11 for v in first.values()), first
    session.close()


def test_a_module_is_done_when_all_its_scenarios_are_done():
    session = booted_session(FakeEngine())
    assert session._modules_done() == []
    module_1 = ["bare_llm", "short_memory", "system_prompt", "reasoning"]
    assert _modules_done_emitted(session, module_1[:3]) == []
    assert _modules_done_emitted(session, module_1) == [1]
    module_2 = ["native_tools", "global_memory", "agent_loop", "network_tools"]
    assert _modules_done_emitted(session, module_1 + module_2) == [1, 2]
    assert _modules_done_emitted(session, module_2) == [2]
    session.close()


def test_with_a_journey_a_module_is_done_when_its_scenarios_of_the_journey_are_done():
    session = booted_session(FakeEngine())
    # « Découverte » holds bare_llm and system_prompt of module 1, native_tools of module 2.
    assert _modules_done_emitted(session, ["bare_llm", "system_prompt"], "discovery") == [1]
    done = ["bare_llm", "system_prompt", "native_tools"]
    assert _modules_done_emitted(session, done, "discovery") == [1, 2]
    session.close()


def _first_modules_on(session, journey: str) -> dict[str, int | None]:
    """The `first_module` of every brick in the `bricks_changed` the journey's choice sends."""
    mark = get_journal().last_seq()
    session.set_journey(journey)
    payload = [e.payload for e in get_journal().events_since(mark) if e.kind == "bricks_changed"]
    assert payload, "choosing a journey sends the bricks again"
    return {b["id"]: b["first_module"] for b in payload[-1]["bricks"]}


def test_on_a_short_journey_first_module_follows_the_journey():
    # Éclair holds short_memory and system_prompt (module 1), native_tools and agent_loop
    # (module 2), rag (module 3) and harness_map (module 11): reasoning, guardrails and
    # subagent are lit by no scenario of it, the extensibility bricks first by harness_map.
    session = booted_session(FakeEngine())
    eclair = _first_modules_on(session, "eclair")
    assert eclair["short_memory"] == 1 and eclair["tools"] == 2 and eclair["rag"] == 3
    assert eclair["mcp"] == 11 and eclair["hooks"] == 11 and eclair["compression"] == 11
    assert {k for k, v in eclair.items() if v is None} == {"reasoning", "guardrails", "subagent"}
    # Découverte has no rag scenario, and no agent_loop: global_memory waits for module 11.
    discovery = _first_modules_on(session, "discovery")
    assert discovery["tools"] == 2 and discovery["global_memory"] == 11
    assert {k for k, v in discovery.items() if v is None} == {
        "reasoning",
        "rag",
        "guardrails",
        "subagent",
    }
    # Back to the whole programme: every brick has its module again.
    full = _first_modules_on(session, "full")
    assert full["reasoning"] == 1 and full["guardrails"] == 6 and None not in full.values()
    session.close()


def test_a_restored_journey_sends_its_first_modules():
    session = booted_session(FakeEngine())
    mark = get_journal().last_seq()
    session.restore_progress("discovery", ["bare_llm"])
    payload = [e.payload for e in get_journal().events_since(mark) if e.kind == "bricks_changed"]
    assert payload and {b["id"]: b["first_module"] for b in payload[-1]["bricks"]}["rag"] is None
    session.close()


def test_module_2_done_reveals_the_bricks_of_modules_1_and_2_only():
    # Criterion 2 on the payload the map reads: with modules 1 and 2 done, exactly the bricks
    # whose first module is 1 or 2 are revealed (the drawing itself is the E2E `harness_map`).
    session = booted_session(FakeEngine())
    module_1 = ["bare_llm", "short_memory", "system_prompt", "reasoning"]
    module_2 = ["native_tools", "global_memory", "agent_loop", "network_tools"]
    done = _modules_done_emitted(session, module_1 + module_2)
    first = {k: b["first_module"] for k, b in _bricks_payload(session).items()}
    revealed = {k for k, n in first.items() if n in done}
    assert revealed == {"short_memory", "system_prompt", "reasoning", "tools", "global_memory"}
    session.close()


@pytest.mark.parametrize("lang", LANGS)
def test_the_k7_texts_exist_in_each_language(lang):
    texts = ui_texts.load_ui_texts(lang)["main"]["harness_map"]
    assert "{n}" in texts["k7_to_discover"]
    for key in ("k7_fills_up", "k7_show_all", "k7_off_path"):
        assert texts[key].strip(), (lang, key)


# ---------- U13: the map along a turn, its filter and its side panel ----------


@pytest.mark.parametrize("lang", LANGS)
def test_the_roles_of_the_map_are_written_as_in_the_glossary(lang):
    roles = ui_texts.load_ui_texts(lang)["main"]["harness_map"]["roles"]
    terms = {key: term["term"] for key, term in glossary.load_terms(lang).items()}
    for role in ("guide", "sensor_computed", "sensor_inferred"):
        assert roles[role] == terms[role], (lang, role)


def test_the_roles_are_named_with_a_capital_in_french():
    assert ui_texts.load_ui_texts("fr")["main"]["harness_map"]["roles"] == {
        "guide": "Guide",
        "sensor": "Capteur",
        "sensor_computed": "Capteur calculé",
        "sensor_inferred": "Capteur déduit",
        "capability": "Capacité",
        "guide_sensor": "Guide et capteur",
    }


@pytest.mark.parametrize("lang", LANGS)
def test_every_brick_finds_the_texts_harness_map_js_composes(lang):
    # harness-map.js builds these keys from the registry's fields: a new combination of roles
    # or a new subsystem must have its text.
    texts = ui_texts.load_ui_texts(lang)["main"]["harness_map"]
    for brick in BRICKS:
        roles = list(brick.roles) or ["capability"]
        assert texts["roles"]["_".join(roles)].strip(), (lang, brick.id)
        assert texts["where"][brick.subsystem].strip(), (lang, brick.id)
        for role in roles:
            assert texts["filter"][f"{role}_text"].strip(), (lang, brick.id)
        if brick.sensor_kind:
            assert texts["detail"][f"sensor_{brick.sensor_kind}"].strip(), (lang, brick.id)
    # Which of its roles is which: said for a brick that has several, and for it alone.
    assert set(texts["detail"]["notes"]) == {b.id for b in BRICKS if len(b.roles) > 1}
    assert "{count}" in texts["filter"]["all_text"]
    assert "{n}" in texts["detail"]["module_value"] and "{title}" in texts["detail"]["module_value"]


def test_the_script_of_the_map_names_no_brick():
    # The roles, disciplines and modules are read from the session, never copied in the script.
    script = (STATIC / "harness-map.js").read_text(encoding="utf-8")
    names = {b.id for b in BRICKS} - set(SUBSYSTEMS)  # « tools » is a subsystem too
    assert {n for n in names if re.search(rf"[\"'`]{n}[\"'`]", script)} == set()
