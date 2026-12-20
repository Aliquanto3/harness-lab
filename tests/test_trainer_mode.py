"""Lot H (H4): the trainer mode, the session's own: its intention, its state, its event, and
the window of notes that follows the scenario."""

from __future__ import annotations

import html
import re
from pathlib import Path

import yaml
from fake_engine import FakeEngine, booted_session
from test_bricks import HEADERS, _client

from harness_lab import config
from harness_lab.trace.catalog import PAYLOAD_MODELS
from harness_lab.trace.journal import get_journal


def _changes(mark: int) -> list[dict]:
    return [e.payload for e in get_journal().events_since(mark) if e.kind == "trainer_mode_changed"]


def test_the_mode_is_off_by_default_and_one_event_comes_per_change():
    session = booted_session(FakeEngine())
    assert session.trainer_mode() is False
    mark = get_journal().last_seq()
    session.set_trainer_mode(False)  # the value held: nothing is emitted
    assert _changes(mark) == []
    session.set_trainer_mode(True)
    session.set_trainer_mode(True)
    assert session.trainer_mode() is True
    assert _changes(mark) == [{"enabled": True}]
    session.set_trainer_mode(False)
    assert _changes(mark) == [{"enabled": True}, {"enabled": False}]
    event = [e for e in get_journal().events_since(mark) if e.kind == "trainer_mode_changed"][0]
    assert event.turn_id is None and event.call_id is None  # never tied to a turn
    PAYLOAD_MODELS["trainer_mode_changed"].model_validate(event.payload)
    session.close()


def test_a_reset_and_a_launch_keep_the_mode():
    session = booted_session(FakeEngine(output="Bonjour."))
    session.set_trainer_mode(True)
    session.launch_scenario("bare_llm")
    session.join()
    assert session.trainer_mode() is True
    mark = get_journal().last_seq()
    session.reset()
    session.join()
    assert session.trainer_mode() is True
    assert _changes(mark) == []
    session.close()


def test_the_intention_sets_the_mode_and_the_state_carries_it():
    session = booted_session(FakeEngine())
    client = _client(session)
    assert client.get("/api/state").json()["trainer_mode"] is False
    response = client.post("/api/intentions/trainer_mode", json={"enabled": True}, headers=HEADERS)
    assert response.status_code == 200
    assert response.json() == {"accepted": True}
    assert client.get("/api/state").json()["trainer_mode"] is True
    assert session.trainer_mode() is True
    client.post("/api/intentions/trainer_mode", json={"enabled": False}, headers=HEADERS)
    assert client.get("/api/state").json()["trainer_mode"] is False
    # A body that is not a boolean is refused, and the mode stays.
    bad = client.post(
        "/api/intentions/trainer_mode", json={"enabled": "peut-être"}, headers=HEADERS
    )
    assert bad.status_code == 422
    assert client.post("/api/intentions/trainer_mode", json={}, headers=HEADERS).status_code == 422
    assert session.trainer_mode() is False
    session.close()


def test_the_notes_window_is_served_and_its_texts_exist_in_every_language():
    session = booted_session(FakeEngine())
    client = _client(session)
    page = client.get("/formateur")
    assert page.status_code == 200
    assert page.headers["content-type"].startswith("text/html")
    assert "<h1" in page.text and 'href="#main-content"' in page.text
    assert 'aria-live="polite"' in page.text
    assert "/static/site-nav.js" not in page.text  # a tool, not a page of the bar
    for name in ("trainer.js", "trainer.css"):
        assert client.get(f"/static/{name}").status_code == 200
    for language in ("fr", "en", "de"):
        session.set_language(language)
        texts = client.get("/api/ui_texts").json()["texts"]["trainer"]
        for key in ("title", "none", "notes_title", "position", "module", "step", "live"):
            assert texts[key], (language, key)
    assert client.get("/api/ui_texts").json()["texts"]["trainer"]["position"] == (
        "Szenario {n} von {total} im Pfad"
    )
    session.close()


def test_every_text_of_the_window_is_in_the_catalogue_and_the_html_keeps_its_french():
    static = Path(__file__).parent.parent / "src" / "harness_lab" / "web" / "static"
    ui = (config.content_dir() / "ui.yaml").read_text(encoding="utf-8")
    french = yaml.safe_load(ui)["trainer"]
    page = (static / "trainer.html").read_text(encoding="utf-8")
    script = (static / "trainer.js").read_text(encoding="utf-8")
    keys = set(re.findall(r'\bt\("trainer\.([a-z_]+)"', script))
    keys |= set(re.findall(r'data-i18n="trainer\.([a-z_]+)"', page))
    # R7: the Journal (app.js) masks the notes in projection with a text of this section.
    keys |= set(
        re.findall(r'\bt\("trainer\.([a-z_]+)"', (static / "app.js").read_text(encoding="utf-8"))
    )
    assert keys and keys <= set(french), sorted(keys - set(french))
    assert set(french) <= keys, sorted(set(french) - keys)  # no orphan text
    for key, text in re.findall(r'data-i18n="trainer\.([a-z_]+)"[^>]*>([^<]+)<', page):
        assert html.unescape(text.strip()) == french[key], key
    # The window writes no intention.
    assert "/api/intentions" not in script and '"POST"' not in script


def test_the_notes_travel_in_the_launch_payload_only():
    """H4: the notes reach the pages through `scenario_changed` only (the bubble and the window
    read them there); no other event of a launch and a turn, nor another field of `/api/state`,
    carries them, so hiding them from the bubble keeps them off the projected screen."""
    session = booted_session(FakeEngine(output="Bonjour."))
    client = _client(session)
    mark = get_journal().last_seq()
    session.set_trainer_mode(True)
    session.launch_scenario("bare_llm")
    session.join()
    events = get_journal().events_since(mark)
    launch = [e.payload for e in events if e.kind == "scenario_changed"][-1]
    program = launch["program"]
    entries = [s for m in program["modules"] for s in m["scenarios"]] + program["transverse"]
    notes = next(s["trainer_notes_text"] for s in entries if s["id"] == "bare_llm")
    assert launch["active"] == "bare_llm" and len(notes) > 20
    carriers = {e.kind for e in events if notes in str(e.payload)}
    assert carriers == {"scenario_changed"}, carriers
    state = client.get("/api/state").json()
    assert notes in str(state["scenario_changed"])
    others = {k for k, v in state.items() if k != "scenario_changed" and notes in str(v)}
    assert others == set(), others
    session.close()


def test_the_journal_mask_text_exists_in_every_language_and_app_js_uses_it():
    """R7: the Journal's raw JSON swaps `trainer_notes_text` for a short translated text while
    the projection is on (the function lives in app.js, the E2E `trainer_mode` plays it)."""
    session = booted_session(FakeEngine())
    client = _client(session)
    for language in ("fr", "en", "de"):
        session.set_language(language)
        texts = client.get("/api/ui_texts").json()["texts"]["trainer"]
        assert texts["notes_masked"].startswith("(") and texts["notes_masked"].endswith(")"), (
            language
        )
    session.close()
    app_js = (Path(config.__file__).parent / "web" / "static" / "app.js").read_text(
        encoding="utf-8"
    )
    # Presence guard only: the behaviour itself is proved by the E2E `trainer_mode`.
    assert 't("trainer.notes_masked")' in app_js
