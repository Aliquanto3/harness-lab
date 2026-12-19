"""D2: « Annuler » puts the session back after an erasure (conversation, bricks, prompt)."""

from __future__ import annotations

import pytest
from fake_engine import FakeEngine, booted_session
from starlette.testclient import TestClient
from test_bricks import HEADERS, _client
from test_turn import _run

from harness_lab.session import undo
from harness_lab.session.app_session import AppSession, SendRefused, UndoRefused


class _Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def _session() -> tuple[AppSession, _Clock]:
    session = booted_session(FakeEngine(output="Bonjour !"))
    clock = _Clock()
    session._undo_clock = clock
    session.set_brick("short_memory", True)
    return session, clock


def _post(client: TestClient, path: str, body: dict | None = None):
    return client.post(path, json=body or {}, headers=HEADERS)


def test_undo_after_clearing_puts_two_turns_back():
    session, _ = _session()
    _run(session, "Un")
    _run(session, "Deux")
    before = list(session._history)
    assert len(before) == 2

    assert session.clear_conversation() is True
    assert session._history == []
    assert session.undo_erase() == "clear_conversation"
    session.join()

    assert session._history == before
    with pytest.raises(UndoRefused) as again:  # one undo only
        session.undo_erase()
    assert again.value.reason == "none"


def test_undo_after_clearing_restores_the_next_turn_context():
    session, _ = _session()
    _run(session, "Un")
    session.clear_conversation()
    session.undo_erase()
    ctx = _run(session, "Deux")["context_rendered"][0]
    assert "history" in {s["kind"] for s in ctx["segments"]}


def test_undo_after_reset_puts_bricks_and_conversation_back():
    session, _ = _session()
    session.set_brick("system_prompt", True)
    _run(session, "Un")
    wanted, history = set(session._wanted), list(session._history)
    assert {"short_memory", "system_prompt"} <= wanted

    assert session.reset() is True
    assert "short_memory" not in session._wanted and session._history == []
    assert session.undo_erase() == "reset"
    session.join()

    assert session._wanted == wanted and session._history == history


def test_undo_restores_the_default_prompt_change():
    session, _ = _session()
    session.set_brick("system_prompt", True)
    session.save_system_prompt("Sois bref.")

    saved = session.save_system_prompt(None)
    assert saved["undo"] is True and session._custom_prompt is None
    assert session.undo_erase() == "default_prompt"
    assert session._custom_prompt == "Sois bref."


def test_default_prompt_with_nothing_to_restore_offers_no_undo():
    session, _ = _session()
    assert session.save_system_prompt(None)["undo"] is False
    with pytest.raises(UndoRefused):
        session.undo_erase()


def test_undo_is_refused_after_the_window():
    session, clock = _session()
    _run(session, "Un")
    session.clear_conversation()
    clock.now += undo.WINDOW_S + undo.GRACE_S + 0.1
    with pytest.raises(UndoRefused) as late:
        session.undo_erase()
    assert late.value.reason == "expired"
    assert session._history == []


def test_undo_is_accepted_up_to_the_window_edge():
    session, clock = _session()
    _run(session, "Un")
    session.clear_conversation()
    clock.now += undo.WINDOW_S
    assert session.undo_erase() == "clear_conversation"


def test_undo_is_refused_once_another_action_changed_the_state():
    session, _ = _session()
    _run(session, "Un")
    session.clear_conversation()
    _run(session, "Deux")  # a new turn after the erasure
    with pytest.raises(UndoRefused) as changed:
        session.undo_erase()
    assert changed.value.reason == "changed"
    assert len(session._history) == 1  # the new turn is kept, nothing was put back


def test_a_second_erasure_replaces_the_snapshot():
    session, _ = _session()
    _run(session, "Un")
    session.clear_conversation()
    session.set_brick("system_prompt", True)  # changes the state: the first offer is void
    with pytest.raises(UndoRefused):
        session.undo_erase()


def test_undo_restores_the_conversation_spend_and_the_memory():
    session, _ = _session()
    _run(session, "Un")
    memory = list(session._memory)
    session.reset()
    session.undo_erase()
    assert session._memory == memory


def test_undo_route_answers_409_with_the_reason_in_french():
    session, clock = _session()
    client = _client(session)
    none = _post(client, "/api/intentions/undo")
    assert none.status_code == 409 and none.json()["detail"] == "Rien à annuler."

    _run(session, "Un")
    cleared = _post(client, "/api/intentions/clear_conversation")
    assert cleared.json() == {"cleared": True, "undo": True}
    clock.now += 60
    late = _post(client, "/api/intentions/undo")
    assert late.status_code == 409
    assert (
        late.json()["detail"] == "Trop tard : l'annulation n'est possible que pendant 10 secondes."
    )


def test_undo_route_puts_the_conversation_back():
    session, _ = _session()
    client = _client(session)
    _run(session, "Un")
    before = list(session._history)
    assert _post(client, "/api/intentions/reset").json() == {"reset": True, "undo": True}
    done = _post(client, "/api/intentions/undo")
    session.join()
    assert done.status_code == 200 and done.json() == {"undone": "reset"}
    assert session._history == before


def test_undo_state_belongs_to_the_session():
    first, _ = _session()
    second, _ = _session()
    _run(first, "Un")
    first.clear_conversation()
    assert second._undo is None
    with pytest.raises(UndoRefused):
        second.undo_erase()


def test_undo_after_a_scenario_reset_puts_the_scenario_back():
    """The E2E's path: a scenario launched, a turn, « Réinitialiser », then « Annuler »."""
    session, _ = _session()
    session.launch_scenario("short_memory")
    session.join()
    _run(session, "Je m'appelle Pascal.")
    wanted, history = set(session._wanted), list(session._history)

    assert session.reset() is True
    session.join()  # the reset's own syncs (preview, RAG, compression) do not void the offer
    assert session._active_scenario is None
    assert session.undo_erase() == "reset"
    session.join()
    assert session._active_scenario == "short_memory"
    assert session._wanted == wanted and session._history == history


def test_a_reset_replaces_a_former_clear_and_expires_with_its_own_window():
    session, clock = _session()
    _run(session, "Un")
    session.clear_conversation()
    _run(session, "Deux")
    clock.now += 5
    assert session.reset() is True
    assert session._undo is not None and session._undo.kind == "reset"
    clock.now += undo.WINDOW_S + undo.GRACE_S + 0.1
    with pytest.raises(UndoRefused) as late:
        session.undo_erase()
    assert late.value.reason == "expired"
    with pytest.raises(UndoRefused) as again:  # the expired snapshot is gone
        session.undo_erase()
    assert again.value.reason == "none"


def test_undo_outside_idle_is_refused_and_keeps_the_offer():
    session, _ = _session()
    _run(session, "Un")
    session.clear_conversation()
    session.state = "model_load"
    with pytest.raises(SendRefused):
        session.undo_erase()
    session.state = "idle"
    assert session.undo_erase() == "clear_conversation"


def test_a_language_change_voids_the_offer():
    session, _ = _session()
    _run(session, "Un")
    session.clear_conversation()  # the language can change once the conversation is empty
    session.set_language("en")
    with pytest.raises(UndoRefused) as void:
        session.undo_erase()
    assert void.value.reason == "none"


def test_an_unreadable_memory_is_not_put_back():
    session, _ = _session()
    session._memory, session._memory_error = [], "unreadable"  # unreadable at boot
    session.reset()  # writes the demonstration over it (FR-39, H5)
    session.join()
    demo = list(session._memory)
    assert demo and session._memory_error is None
    session.undo_erase()
    session.join()
    assert session._memory == demo
