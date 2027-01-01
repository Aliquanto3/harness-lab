"""Lot H (H1): the guided tour's evaluation (pure), its state in the session, its events and
its intentions. The guide calls no model and touches no cache, spend nor counter."""

from __future__ import annotations

import pytest
from fake_engine import FakeEngine, booted_session
from test_bricks import HEADERS, _client

from harness_lab.session import guide
from harness_lab.trace.catalog import PAYLOAD_MODELS
from harness_lab.trace.journal import get_journal

SHORT = ["turn_completed:1", "turn_completed:2", "brick_off:short_memory", "turn_completed:3"]
ON = frozenset({"short_memory"})
OFF = frozenset()
DEFAULT = ("bricks", ON, "défaut", True)


def _bricks(wanted: frozenset[str], text: str = "défaut", default: bool = True) -> tuple:
    return ("bricks", wanted, text, default)


# ---------- `guide.evaluate`, pure ----------


def test_no_fact_no_step_done_and_the_first_is_current():
    done = guide.evaluate(SHORT, [DEFAULT])
    assert done == [False, False, False, False]
    assert guide.current(done) == 0
    assert guide.current([]) is None
    assert guide.current([True, True]) is None


def test_turns_check_their_steps_one_by_one():
    facts = [DEFAULT, ("turn",)]
    assert guide.evaluate(SHORT, facts) == [True, False, False, False]
    facts.append(("turn",))
    assert guide.evaluate(SHORT, facts) == [True, True, False, False]


def test_a_turn_before_the_previous_step_does_not_check_a_later_turn_step():
    """Three turns, then the memory off: « Renvoyez le second prompt » waits for a 4th turn."""
    facts = [DEFAULT, ("turn",), ("turn",), ("turn",), _bricks(OFF)]
    assert guide.evaluate(SHORT, facts) == [True, True, True, False]
    assert guide.evaluate(SHORT, [*facts, ("turn",)]) == [True, True, True, True]


def test_turn_completed_n_counts_from_the_launch():
    """`turn_completed:2` needs two turns: one turn after step 1 is not enough."""
    conditions = ["manual", "turn_completed:2"]
    facts = [DEFAULT, ("mark", 0, True), ("turn",)]
    assert guide.evaluate(conditions, facts) == [True, False]
    assert guide.evaluate(conditions, [*facts, ("turn",)]) == [True, True]


def test_a_waiting_step_stops_the_evaluation_of_the_next_ones():
    """The memory off before any turn: step 3 is not checked before steps 1 and 2."""
    facts = [DEFAULT, _bricks(OFF)]
    assert guide.evaluate(SHORT, facts) == [False, False, False, False]
    # Once step 2 is done, the state already holds: step 3 is checked on the same fact.
    facts += [("turn",), ("turn",)]
    assert guide.evaluate(SHORT, facts) == [True, True, True, False]


def test_a_step_turned_back_on_is_not_done_any_more():
    facts = [DEFAULT, ("turn",), ("turn",), _bricks(OFF)]
    assert guide.evaluate(SHORT, facts)[2] is True
    # Sticky: once done, a step stays done (the learner moved on).
    assert guide.evaluate(SHORT, [*facts, DEFAULT])[2] is True


def test_manual_and_front_steps_do_not_block_and_a_later_step_checks_them():
    """« LLM nu »: sending without the chip checks « Choisissez le prompt » too; the reading
    step waits for its tick."""
    bare = ["prompt_filled:0", "turn_completed:1", "manual"]
    assert guide.evaluate(bare, [DEFAULT, ("turn",)]) == [True, True, False]
    assert guide.evaluate(bare, [DEFAULT, ("signal", "prompt_filled:0")]) == [True, False, False]
    assert guide.evaluate(bare, [DEFAULT, ("signal", "prompt_filled:1")]) == [False] * 3
    facts = [DEFAULT, ("turn",), ("mark", 2, True)]
    assert guide.evaluate(bare, facts) == [True, True, True]


def test_reasoning_unfolded_or_skipped():
    reasoning = [
        "turn_completed:1",
        "manual",
        "brick_off:reasoning",
        "turn_completed:2",
        "compare_opened",
    ]
    on = _bricks(frozenset({"reasoning"}))
    off = _bricks(OFF)
    # The brick off without ticking « Dépliez »: step 3 checks step 2 too.
    assert guide.evaluate(reasoning, [on, ("turn",), off]) == [True, True, True, False, False]
    facts = [on, ("turn",), off, ("turn",), ("signal", "compare_opened")]
    assert guide.evaluate(reasoning, facts) == [True] * 5
    # « Comparer » opened too early counts once its turn comes (a state, not an edge).
    early = [on, ("signal", "compare_opened"), ("turn",), off, ("turn",)]
    assert guide.evaluate(reasoning, early) == [True] * 5


def test_prompt_changed_since_the_launch_and_not_the_default():
    system = ["turn_completed:1", "prompt_changed", "turn_completed:2"]
    base = _bricks(ON, "défaut", True)
    pirate = _bricks(ON, "pirate", False)
    assert guide.evaluate(system, [base, ("turn",), pirate]) == [True, True, False]
    assert guide.evaluate(system, [base, ("turn",), pirate, ("turn",)]) == [True, True, True]
    # Changed before the first turn: the state holds once step 1 is done.
    assert guide.evaluate(system, [base, pirate, ("turn",)]) == [True, True, False]
    # A custom prompt already there at the launch (the baseline) is no change.
    assert guide.evaluate(system, [pirate, ("turn",)]) == [True, False, False]
    # Back to the default before step 1 is done: nothing to check.
    assert guide.evaluate(system, [base, pirate, base, ("turn",)]) == [True, False, False]


def test_a_tick_checks_the_earlier_steps_and_an_untick_reopens_from_there():
    conditions = ["manual", "manual", "manual"]
    assert guide.evaluate(conditions, [("mark", 1, True)]) == [True, True, False]
    assert guide.evaluate(conditions, [("mark", 2, True), ("mark", 1, False)]) == [
        True,
        False,
        False,
    ]
    assert guide.evaluate(conditions, [("mark", 7, True), ("mark", -1, True)]) == [False] * 3


@pytest.mark.parametrize(
    ("term", "vocabulary", "parsed"),
    [
        ("turn_completed:3", guide.CONDITIONS, ("turn_completed", 3)),
        ("brick_off:short_memory", guide.CONDITIONS, ("brick_off", "short_memory")),
        ("prompt_filled:0", guide.CONDITIONS, ("prompt_filled", 0)),
        ("manual", guide.CONDITIONS, ("manual", None)),
        ("chip:1", guide.TARGETS, ("chip", 1)),
        ("send", guide.TARGETS, ("send", None)),
        ("send:0", guide.ACTIONS, ("send", 0)),
        ("set_system_prompt", guide.ACTIONS, ("set_system_prompt", None)),
    ],
)
def test_parse_reads_each_term(term, vocabulary, parsed):
    assert guide.parse(term, vocabulary) == parsed


@pytest.mark.parametrize(
    ("term", "vocabulary"),
    [
        ("turn_completed:0", guide.CONDITIONS),
        ("turn_completed:x", guide.CONDITIONS),
        ("prompt_filled:-1", guide.CONDITIONS),
        ("brick_off:", guide.CONDITIONS),
        ("manual:1", guide.CONDITIONS),
        ("send:0", guide.TARGETS),
        ("open_compare:1", guide.ACTIONS),
        ("hover", guide.TARGETS),
    ],
)
def test_parse_refuses_a_malformed_term(term, vocabulary):
    with pytest.raises(ValueError, match="guide:"):
        guide.parse(term, vocabulary)


# ---------- the session ----------


def _guides(mark: int) -> list[dict]:
    return [e.payload for e in get_journal().events_since(mark) if e.kind == "guide_changed"]


def _events(mark: int, kind: str) -> list:
    return [e for e in get_journal().events_since(mark) if e.kind == kind]


def test_a_launch_emits_the_tour_and_turns_move_it():
    session = booted_session(FakeEngine(output="Bonjour."))
    mark = get_journal().last_seq()
    session.launch_scenario("short_memory")
    session.join()
    assert _guides(mark)[-1] == {
        "enabled": True,
        "scenario": "short_memory",
        "steps": [{"done": False}] * 4,
        "current": 0,
    }
    mark = get_journal().last_seq()
    session.send("Je m'appelle Pascal.")
    session.join()
    states = _events(mark, "guide_changed")
    assert [s.payload["current"] for s in states] == [1]
    assert states[0].turn_id is None and states[0].call_id is None
    ended = _events(mark, "turn_ended")[0]
    assert ended.seq < states[0].seq  # after the turn's end, outside the turn
    session.send("Comment je m'appelle ?")
    session.join()
    session.set_brick("short_memory", False)
    assert session.guide_payload()["current"] == 3
    session.send("Comment je m'appelle ?")
    session.join()
    assert session.guide_payload() == {
        "enabled": True,
        "scenario": "short_memory",
        "steps": [{"done": True}] * 4,
        "current": None,
    }
    session.close()


def test_a_relaunch_restarts_the_tour_and_a_reset_keeps_the_setting():
    session = booted_session(FakeEngine(output="Bonjour."))
    session.launch_scenario("bare_llm")
    session.join()
    session.send("Quelle heure est-il ?")
    session.join()
    assert session.guide_payload()["current"] == 2
    session.set_guide_enabled(False)
    session.launch_scenario("bare_llm")
    session.join()
    assert session.guide_payload() == {
        "enabled": False,
        "scenario": "bare_llm",
        "steps": [{"done": False}] * 3,
        "current": 0,
    }
    mark = get_journal().last_seq()
    session.reset()
    session.join()
    assert _guides(mark)[-1] == {"enabled": False, "scenario": None, "steps": [], "current": None}
    session.set_guide_enabled(True)
    assert session.guide_payload()["enabled"] is True
    session.close()


def test_an_unchanged_state_emits_nothing():
    session = booted_session(FakeEngine())
    session.launch_scenario("short_memory")
    session.join()
    mark = get_journal().last_seq()
    session.set_brick("tools", True)  # a brick no step names: same state
    session.set_guide_enabled(True)  # already shown
    assert _guides(mark) == []
    session.close()


def test_an_untick_the_session_overrides_is_emitted_again():
    """Review H1: the page unticked the box locally; the session ticks it again (the turn
    still counts) and says so, even though its state did not change."""
    session = booted_session(FakeEngine(output="Bonjour."))
    session.launch_scenario("short_memory")
    session.join()
    session.send("Je m'appelle Pascal.")
    session.join()
    mark = get_journal().last_seq()
    session.guide_mark(0, False)
    states = _guides(mark)
    assert len(states) == 1
    assert states[0]["steps"][0] == {"done": True} and states[0]["current"] == 1
    session.close()


def test_clearing_the_conversation_restarts_the_tour_and_undo_puts_it_back():
    """Review H1: « Effacer la conversation » restarts the tour as a launch does; the bricks
    keep their state (a brick already off still checks its step); « Annuler » puts the
    progress back with the conversation."""
    session = booted_session(FakeEngine(output="Bonjour."))
    session.launch_scenario("short_memory")
    session.join()
    session.send("Je m'appelle Pascal.")
    session.join()
    session.send("Comment je m'appelle ?")
    session.join()
    session.set_brick("short_memory", False)
    assert session.guide_payload()["current"] == 3
    mark = get_journal().last_seq()
    assert session.clear_conversation() is True
    assert _guides(mark)[-1]["current"] == 0
    session.guide_signal("prompt_filled:0")  # a chip after the erasure keeps « Annuler »
    assert session.undo_erase() == "clear_conversation"
    assert session.guide_payload()["current"] == 3
    session.clear_conversation()
    session.send("Je m'appelle Pascal.")
    session.join()
    session.send("Comment je m'appelle ?")
    session.join()
    # the memory is still off since before the clear: step 3 is checked at once
    assert session.guide_payload()["current"] == 3
    session.close()


def test_undo_of_a_reset_puts_the_tour_back():
    session = booted_session(FakeEngine(output="Bonjour."))
    session.launch_scenario("bare_llm")
    session.join()
    session.send("Quelle heure est-il ?")
    session.join()
    assert session.guide_payload()["current"] == 2
    assert session.reset() is True
    session.join()
    assert session.guide_payload()["scenario"] is None
    assert session.undo_erase() == "reset"
    session.join()
    assert session.guide_payload()["scenario"] == "bare_llm"
    assert session.guide_payload()["current"] == 2
    session.close()


def test_the_prompt_step_follows_the_saved_prompt():
    session = booted_session(FakeEngine(output="Arr."))
    session.launch_scenario("system_prompt")
    session.join()
    session.send("Présente-toi.")
    session.join()
    session.save_system_prompt("Réponds toujours en une phrase, comme un pirate.")
    assert session.guide_payload()["current"] == 2
    session.replay()
    session.join()
    assert session.guide_payload()["current"] is None
    session.close()


def test_guide_do_writes_the_journal_line_and_touches_nothing_else():
    engine = FakeEngine(output="Bonjour.")
    session = booted_session(engine)
    session.launch_scenario("short_memory")
    session.join()
    calls, spend = len(engine.calls), session.consumption()
    mark = get_journal().last_seq()
    session.guide_do(2)
    action = _events(mark, "guide_action")
    assert len(action) == 1
    assert action[0].payload == {
        "scenario": "short_memory",
        "step": 2,
        "message_text": "Étape faite à votre place : 3 sur 4, Éteignez la mémoire courte.",
    }
    assert action[0].turn_id is None and action[0].actor == "user"
    PAYLOAD_MODELS["guide_action"].model_validate(action[0].payload)
    # A step the session sees (`brick_off`) is not checked by the line: the brick is still on.
    assert session.guide_payload()["steps"][2] == {"done": False}
    kinds = {e.kind for e in get_journal().events_since(mark)}
    assert kinds == {"guide_action"}  # no model call, preview, cache nor spend event
    assert (len(engine.calls), session.consumption()) == (calls, spend)
    session.close()


def test_guide_do_checks_a_step_only_the_page_sees():
    session = booted_session(FakeEngine())
    session.launch_scenario("bare_llm")
    session.join()
    session.guide_do(0)  # « Choisissez le prompt suggéré » : the page filled the field
    assert session.guide_payload()["current"] == 1
    session.close()


def test_guide_do_and_mark_refuse_an_unknown_step():
    session = booted_session(FakeEngine())
    with pytest.raises(KeyError):
        session.guide_do(0)  # no scenario
    session.launch_scenario("bare_llm")
    session.join()
    for step in (3, -1):
        with pytest.raises(KeyError):
            session.guide_do(step)
        with pytest.raises(KeyError):
            session.guide_mark(step, True)
    # A scenario without a tour: the test's own content, as every shipped one gets its steps.
    session._scenarios.scenarios["skills"].guide_steps = None
    session.launch_scenario("skills")
    session.join()
    with pytest.raises(KeyError):
        session.guide_mark(0, True)
    with pytest.raises(ValueError):
        session.guide_signal("turn_completed:1")  # the session's own, never the page's
    session.close()


def test_the_api_routes_and_state():
    session = booted_session(FakeEngine(output="Bonjour."))
    client = _client(session)
    assert client.post(
        "/api/intentions/scenario", json={"scenario_id": "bare_llm"}, headers=HEADERS
    ).is_success
    session.join()
    state = client.get("/api/state").json()["guide_changed"]
    assert state == {
        "enabled": True,
        "scenario": "bare_llm",
        "steps": [{"done": False}] * 3,
        "current": 0,
    }
    response = client.post(
        "/api/intentions/guide_mark", json={"signal": "prompt_filled:0"}, headers=HEADERS
    )
    assert response.json() == {"accepted": True}
    assert session.guide_payload()["current"] == 1
    for body, status in (
        ({"signal": "manual"}, 422),
        ({"signal": "turn_completed:1"}, 422),
        ({}, 422),
        ({"step": 0, "signal": "compare_opened"}, 422),
        ({"step": 9}, 404),
    ):
        response = client.post("/api/intentions/guide_mark", json=body, headers=HEADERS)
        assert response.status_code == status, body
    assert "Étape inconnue" in response.json()["detail"]
    assert client.post(
        "/api/intentions/guide_mark", json={"step": 2, "done": True}, headers=HEADERS
    ).is_success
    assert session.guide_payload()["current"] is None
    assert (
        client.post("/api/intentions/guide_do", json={"step": 3}, headers=HEADERS).status_code
        == 404
    )
    assert client.post("/api/intentions/guide_do", json={"step": 1}, headers=HEADERS).is_success
    assert client.post(
        "/api/intentions/guide_enabled", json={"enabled": False}, headers=HEADERS
    ).is_success
    assert client.get("/api/state").json()["guide_changed"]["enabled"] is False
    session.close()


def test_the_guide_payload_validates_against_the_catalog():
    session = booted_session(FakeEngine())
    session.launch_scenario("reasoning")
    session.join()
    PAYLOAD_MODELS["guide_changed"].model_validate(session.guide_payload())
    session.close()
