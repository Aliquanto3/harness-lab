"""Lot H (H4): the trainer mode, the session's own: its intention, its state, its event, and
the window of notes that follows the scenario."""

from __future__ import annotations

from fake_engine import FakeEngine, booted_session
from test_bricks import HEADERS, _client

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
