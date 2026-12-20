"""Lot H (H2): the short journeys (« éclair », « découverte ») and the progress, the session's
own: scenarios done, journey chosen, in memory (the browser keeps them), kept by a reset,
never shared."""

from __future__ import annotations

import copy

import pytest
import yaml
from fake_engine import FakeEngine, booted_session
from pydantic import ValidationError
from test_bricks import HEADERS, _client

from harness_lab import config
from harness_lab.scenarios import ScenariosContent
from harness_lab.trace.journal import get_journal

ECLAIR = [
    "bare_llm",
    "short_memory",
    "system_prompt",
    "native_tools",
    "agent_loop",
    "rag",
    "harness_map",
]
DISCOVERY = ["bare_llm", "system_prompt", "native_tools", "harness_map"]


def _raw() -> dict:
    return yaml.safe_load((config.content_dir() / "scenarios.yaml").read_text(encoding="utf-8"))


def _progress(session) -> dict:
    return session._progress()


def _turn(session, scenario: str) -> None:
    session.launch_scenario(scenario)
    session.join()
    session.send("Bonjour")
    session.join()


# ---------- the content ----------


def test_the_journeys_are_the_declared_ones_with_their_durations():
    content = ScenariosContent.model_validate(_raw())
    assert list(content.journeys) == ["eclair", "discovery"]
    assert (content.journeys["eclair"].duration_min, content.journeys["eclair"].scenarios) == (
        45,
        ECLAIR,
    )
    assert (
        content.journeys["discovery"].duration_min,
        content.journeys["discovery"].scenarios,
    ) == (
        15,
        DISCOVERY,
    )
    payload = content.payload()
    assert [(j["id"], j["duration_min"]) for j in payload["journeys"]] == [
        ("eclair", 45),
        ("discovery", 15),
    ]


def test_every_journey_scenario_is_a_module_scenario_in_every_language():
    for lang in ("fr", "en", "de"):
        path = config.localized_path(config.content_dir(), "scenarios.yaml", lang)
        content = ScenariosContent.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
        in_modules = {i for m in content.program for i in m.scenarios}
        assert {i for j in content.journeys.values() for i in j.scenarios} <= in_modules
        assert {k: j.scenarios for k, j in content.journeys.items()} == {
            "eclair": ECLAIR,
            "discovery": DISCOVERY,
        }


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda j: j.update(scenarios=["bare_llm", "nope"]), "not in a module"),
        (lambda j: j.update(scenarios=["bare_llm", "bare_llm"]), "named twice"),
        (lambda j: j.update(scenarios=["bare_llm", "cache_bilan"]), "not in a module"),  # annex
        (lambda j: j.update(duration_min=200), "does not fit"),
        (lambda j: j.update(duration_min=6), "does not fit"),  # 4 scenarios, 2 min at least each
    ],
)
def test_an_incoherent_journey_is_refused(change, message):
    raw = copy.deepcopy(_raw())
    change(raw["journeys"]["discovery"])
    with pytest.raises(ValidationError, match=message):
        ScenariosContent.model_validate(raw)


def test_the_full_programme_id_is_reserved():
    raw = copy.deepcopy(_raw())
    raw["journeys"]["full"] = raw["journeys"]["discovery"]
    with pytest.raises(ValidationError, match="whole programme"):
        ScenariosContent.model_validate(raw)


# ---------- the session ----------


def test_by_default_the_full_programme_and_nothing_done():
    session = booted_session(FakeEngine(output="Bonjour."))
    assert _progress(session) == {"journey": "full", "done": []}
    session.close()


def test_a_completed_turn_makes_the_scenario_done_once_and_emits_it():
    session = booted_session(FakeEngine(output="Bonjour."))
    session.launch_scenario("bare_llm")
    session.join()
    assert _progress(session)["done"] == []  # launched, not done
    mark = get_journal().last_seq()
    session.send("Bonjour")
    session.join()
    session.send("Encore")
    session.join()
    assert _progress(session)["done"] == ["bare_llm"]
    emitted = [
        e.payload
        for e in get_journal().events_since(mark)
        if e.kind == "scenario_changed" and e.payload["refresh"]
    ]
    assert emitted[-1]["progress"] == {"journey": "full", "done": ["bare_llm"]}
    session.close()


def test_a_reset_keeps_the_journey_and_the_progress():
    session = booted_session(FakeEngine(output="Bonjour."))
    session.set_journey("eclair")
    _turn(session, "bare_llm")
    session.reset()
    session.join()
    assert _progress(session) == {"journey": "eclair", "done": ["bare_llm"]}
    session.close()


def test_the_progress_is_never_written_to_the_shared_settings():
    """`settings.json` is the data folder's, shared by every session: the progress stays out."""
    session = booted_session(FakeEngine(output="Bonjour."))
    session.set_journey("discovery")
    _turn(session, "bare_llm")
    session.close()
    assert "progress" not in config.read_settings()


def test_two_sessions_have_independent_progress():
    # The second session boots AFTER the first made progress: it must not inherit it.
    first = booted_session(FakeEngine(output="Bonjour."))
    first.set_journey("eclair")
    _turn(first, "short_memory")
    second = booted_session(FakeEngine(output="Bonjour."))
    assert _progress(first) == {"journey": "eclair", "done": ["short_memory"]}
    assert _progress(second) == {"journey": "full", "done": []}
    first.close()
    second.close()


def test_an_old_progress_in_the_settings_is_ignored():
    config.save_setting("progress", {"journey": "eclair", "done": ["bare_llm"]})
    session = booted_session(FakeEngine(output="Bonjour."))
    assert _progress(session) == {"journey": "full", "done": []}
    session.close()


def test_the_browser_gives_its_progress_back_unknown_ids_dropped():
    session = booted_session(FakeEngine(output="Bonjour."))
    client = _client(session)
    mark = get_journal().last_seq()
    body = {"journey_id": "eclair", "done": ["rag", "gone", "bare_llm", "rag"]}
    response = client.post("/api/intentions/progress", json=body, headers=HEADERS)
    assert response.status_code == 200
    # In the programme's order, unknown and repeated ids dropped.
    assert _progress(session) == {"journey": "eclair", "done": ["bare_llm", "rag"]}
    emitted = [e for e in get_journal().events_since(mark) if e.kind == "scenario_changed"]
    assert emitted[-1].payload["progress"] == {"journey": "eclair", "done": ["bare_llm", "rag"]}
    client.post(
        "/api/intentions/progress", json={"journey_id": "gone", "done": []}, headers=HEADERS
    )
    assert _progress(session) == {"journey": "full", "done": []}
    too_many = {"journey_id": "full", "done": ["x"] * 201}
    assert (
        client.post("/api/intentions/progress", json=too_many, headers=HEADERS).status_code == 422
    )
    session.close()


def test_an_unknown_journey_is_refused():
    session = booted_session(FakeEngine(output="Bonjour."))
    with pytest.raises(KeyError):
        session.set_journey("nope")
    client = _client(session)
    response = client.post("/api/intentions/journey", json={"journey_id": "nope"}, headers=HEADERS)
    assert response.status_code == 404
    ok = client.post("/api/intentions/journey", json={"journey_id": "eclair"}, headers=HEADERS)
    assert ok.status_code == 200
    assert _progress(session)["journey"] == "eclair"
    again = client.post("/api/intentions/journey", json={"journey_id": "full"}, headers=HEADERS)
    assert again.is_success
    assert _progress(session)["journey"] == "full"
    session.close()
