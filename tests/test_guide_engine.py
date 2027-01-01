"""Lot V (V7): the guided tour beyond module 1. The moments and states `evaluate` reads (pure),
a turn that ends without the awaited tool, and what the session observes: tools run, blocked or
refused, the conversation cleared, an overflow card answered, an evaluation run over."""

from __future__ import annotations

import pytest
from fake_engine import FakeEngine, booted_session
from test_compaction import overflow, session_with_history, settle
from test_hooks import answer, hooks_session, run_asked
from test_tools import call

from harness_lab.session import guide
from harness_lab.trace.catalog import PAYLOAD_MODELS
from harness_lab.trace.journal import get_journal

START, TURN = ("turn_start",), ("turn",)


def _on(*wanted: str, options: tuple[str, ...] = ()) -> tuple:
    return ("bricks", frozenset(wanted), "défaut", True, frozenset(options))


def _ran(name: str) -> tuple:
    return ("tool", name, True)


def _stopped(name: str) -> tuple:
    return ("tool", name, False)


def _event(name: str) -> tuple:
    return ("event", name)


# ---------- `guide.evaluate`, a table ----------


@pytest.mark.parametrize(
    ("conditions", "facts", "done"),
    [
        # a tool run since the launch; another tool, a blocked or refused call do not count
        (["tool_called:remember"], [START, _ran("remember")], [True]),
        (["tool_called:remember"], [START, _ran("calculator"), TURN], [False]),
        (["tool_called:read_file"], [START, _stopped("read_file"), TURN], [False]),
        # … but for the scenario that shows the block
        (["tool_asked:read_file"], [START, _stopped("read_file")], [True]),
        (["tool_asked:read_file"], [START, _ran("read_file")], [True]),
        # called too early: before the previous step was done
        (["brick_off:rag", "tool_called:x"], [_ran("x"), _on("tools")], [True, False]),
        (["brick_off:rag", "tool_called:x"], [_ran("x"), _on(), _ran("x")], [True, True]),
        # the turn whose tool checked step 1 is not « the second prompt »
        (
            ["tool_called:x", "step_opened:tool", "turn_completed:2"],
            [START, TURN, START, _ran("x"), ("signal", "step_opened:tool"), TURN],
            [True, True, False],
        ),
        (
            ["tool_called:x", "step_opened:tool", "turn_completed:2"],
            [START, _ran("x"), ("signal", "step_opened:tool"), TURN, START, TURN],
            [True, True, True],
        ),
        # states
        (["brick_on:rag"], [_on()], [False]),
        (["brick_on:rag"], [_on(), _on("rag")], [True]),
        (["brick_on:rag"], [], [False]),
        (["brick_off:rag", "brick_on:rag"], [_on("rag"), _on()], [True, False]),
        (["brick_off:rag", "brick_on:rag"], [_on("rag"), _on(), _on("rag")], [True, True]),
        (["option_on:tools.calculator"], [_on("tools")], [False]),
        (["option_on:tools.calculator"], [_on(options=("tools.calculator",))], [True]),
        (["option_off:tools.calculator"], [_on(options=("tools.calculator",))], [False]),
        (["option_off:tools.calculator"], [_on("tools")], [True]),
        (["option_off:tools.calculator"], [], [False]),
        (["trio_cut"], [_on(options=("trio",))], [False]),
        (["trio_cut"], [_on(options=("trio",)), _on()], [True]),
        # moments, after the previous step only
        (["approval_resolved"], [_event("approval_resolved")], [True]),
        (["approval_resolved"], [_event("overflow_resolved")], [False]),
        (["overflow_resolved"], [_event("overflow_resolved")], [True]),
        (["conversation_cleared"], [_event("conversation_cleared")], [True]),
        (["cache_cleared"], [_event("cache_cleared")], [True]),
        (["turn_completed:1", "cache_cleared"], [_event("cache_cleared"), TURN], [True, False]),
        (["eval_run_ended:1", "eval_run_ended:2"], [_event("eval_run_ended")], [True, False]),
        (["eval_run_ended:2"], [_event("eval_run_ended")] * 2, [True]),
        # a turn that ended otherwise is read too, without being a completed one
        (["turn_ended:1"], [START, ("turn_over", "blocked")], [True]),
        (["turn_completed:1"], [START, ("turn_over", "limit")], [False]),
        (["turn_ended:2"], [START, TURN, START, ("turn_over", "overflow")], [True]),
        # what the learner opens: once the previous step is done, never before
        (["turn_completed:1", "map_opened"], [("signal", "map_opened"), TURN], [True, False]),
        (["turn_completed:1", "map_opened"], [TURN, ("signal", "map_opened")], [True, True]),
        (["spend_opened", "turn_completed:1"], [START, TURN], [True, True]),
        (["drawer_opened:rag"], [("signal", "drawer_opened:mcp")], [False]),
        (["drawer_opened:rag"], [("signal", "drawer_opened:rag")], [True]),
        # a step passed by hand without its turn: the second prompt is checked by one sending
        (
            ["tool_called:x", "step_opened:tool_doc", "turn_completed:2"],
            [("mark", 1, True), START, TURN],
            [True, True, True],
        ),
        (
            ["turn_completed:1", "turn_completed:2", "turn_completed:3"],
            [("mark", 0, True), START, TURN],
            [True, True, False],
        ),
        (["eval_run_ended:1", "eval_run_ended:2"], [("mark", 0, True)], [True, False]),
        # unticked by hand, a tool step whose call still holds is ticked again, as a turn is
        (["tool_called:x"], [_ran("x"), ("mark", 0, False)], [True]),
        (
            ["tool_called:x", "manual"],
            [_ran("x"), ("mark", 1, True), ("mark", 1, False)],
            [True, False],
        ),
    ],
)
def test_evaluate(conditions, facts, done):
    assert guide.evaluate(conditions, facts) == done


@pytest.mark.parametrize(
    ("conditions", "facts", "missed"),
    [
        (["tool_called:x"], [], None),
        (["tool_called:x"], [START], None),
        (["tool_called:x"], [START, TURN], 0),
        (["tool_called:x"], [START, _stopped("x"), TURN], 0),
        (["tool_asked:x"], [START, ("turn_over", "limit")], 0),
        # withheld or refused for its size: the model had nothing to answer for
        (["tool_called:x"], [START, ("turn_over", "overflow")], None),
        (["tool_called:x"], [START, ("turn_over", "blocked")], None),
        # the next turn starts, then calls the tool, or the step is passed by hand
        (["tool_called:x"], [START, TURN, START], None),
        (["tool_called:x"], [START, TURN, START, _ran("x"), TURN], None),
        (["tool_called:x", "manual"], [START, TURN, ("mark", 0, True)], None),
        # only since the previous step, and only for a step about a tool
        (["turn_completed:1", "tool_called:x"], [START, TURN], None),
        (["turn_completed:1", "tool_called:x"], [START, TURN, START, TURN], 1),
        (["turn_completed:2"], [START, TURN], None),
        ([], [START, TURN], None),
    ],
)
def test_missed(conditions, facts, missed):
    assert guide.missed(conditions, facts) == missed


@pytest.mark.parametrize(
    ("facts", "awaited"),
    [
        ([], False),
        ([_ran("remember")], True),
        ([_ran("remember"), _event("conversation_cleared")], False),
    ],
)
def test_clearing_is_awaited_by_its_step_alone(facts, awaited):
    conditions = ["tool_called:remember", "conversation_cleared", "turn_completed:2"]
    assert guide.waits_for("conversation_cleared", conditions, facts) is awaited


@pytest.mark.parametrize(
    ("term", "vocabulary", "cause"),
    [
        ("step_opened:robot", guide.CONDITIONS, "no such step type"),
        ("open_step", guide.ACTIONS, "needs an argument"),
        ("open_page:/nowhere", guide.ACTIONS, "no such page"),
        ("option_on:calculator", guide.ACTIONS, "its option"),
        ("option_on:tools.", guide.ACTIONS, "its option"),
        ("clear:1", guide.ACTIONS, "no argument"),
        ("eval_run_ended:0", guide.CONDITIONS, "from 1"),
        ("approve", guide.ACTIONS, "unknown term"),
    ],
)
def test_parse_refuses_a_malformed_new_term(term, vocabulary, cause):
    with pytest.raises(ValueError, match=cause):
        guide.parse(term, vocabulary)


def test_the_pages_of_the_vocabulary_are_the_application_s():
    from test_bricks import _client

    session = booted_session(FakeEngine())
    client = _client(session)
    assert [client.get(page).status_code for page in guide.PAGES] == [200] * len(guide.PAGES)
    session.close()


# ---------- the session ----------


def _launched(outputs, scenario: str):
    _, session = hooks_session(outputs)
    session.launch_scenario(scenario)
    session.join()
    return session


def _steps(session) -> list[dict]:
    return session.guide_payload()["steps"]


def test_a_turn_without_the_tool_is_missed_then_the_next_turn_calls_it():
    session = _launched(
        ["Il est midi.", call("get_datetime"), "Il est 15 h."],
        "native_tools",
    )
    session.send("Quelle heure est-il ?")
    session.join()
    assert _steps(session) == [{"done": False, "missed": True}, {"done": False}, {"done": False}]
    PAYLOAD_MODELS["guide_changed"].model_validate(session.guide_payload())
    mark = get_journal().last_seq()
    session.replay()
    session.join()
    states = [e.payload for e in get_journal().events_since(mark) if e.kind == "guide_changed"]
    assert states[0]["steps"][0] == {"done": False}  # as soon as the turn starts
    assert _steps(session) == [{"done": True}, {"done": False}, {"done": False}]
    # the page alone sees the two steps left
    session.guide_signal("step_opened:tool")
    session.guide_signal("step_opened:reinject")
    assert session.guide_payload()["current"] is None
    session.close()


def test_clearing_goes_on_with_the_tour_that_asks_for_it_and_undo_goes_back():
    session = _launched(
        [call("remember", text="Trois points."), "Noté.", "Bonjour."], "global_memory"
    )
    session.send("Retiens que je préfère trois points.")
    session.join()
    assert session.guide_payload()["current"] == 1
    assert session.clear_conversation() is True
    assert session.guide_payload()["current"] == 2  # not back to the first step
    assert session.undo_erase() == "clear_conversation"
    assert session.guide_payload()["current"] == 1
    session.clear_conversation()
    session.send("Rappelle-moi mon prénom.")
    session.join()
    assert session.guide_payload()["current"] == 3
    session.guide_do(3)  # the card, which the page opened
    assert session.guide_payload()["current"] is None
    session.clear_conversation()  # nobody asks for it any more: the tour starts again
    assert session.guide_payload()["current"] == 0
    session.close()


def test_clearing_before_its_step_starts_the_tour_again():
    session = _launched(["Bonjour."], "global_memory")
    session.send("Bonjour")
    session.join()
    assert _steps(session)[0] == {"done": False, "missed": True}
    session.clear_conversation()
    assert _steps(session) == [{"done": False}] * 4
    session.close()


def test_an_action_over_after_another_scenario_was_launched_checks_nothing_there():
    from test_bricks import HEADERS, _client

    session = _launched([], "native_tools")
    session.launch_scenario("agent_loop")  # while the step of « Outils natifs » was under way
    session.join()
    mark = get_journal().last_seq()
    client = _client(session)
    for intention, body in (
        ("guide_mark", {"step": 1, "done": True}),
        ("guide_mark", {"signal": "step_opened:tool"}),
        ("guide_do", {"step": 1}),
    ):
        late = client.post(
            f"/api/intentions/{intention}",
            json={**body, "scenario": "native_tools"},
            headers=HEADERS,
        )
        assert late.status_code == 404, intention
    assert _steps(session) == [{"done": False}, {"done": False}]
    assert not [e for e in get_journal().events_since(mark) if e.kind.startswith("guide_")]
    shown = {"step": 1, "done": True, "scenario": "agent_loop"}
    assert client.post("/api/intentions/guide_mark", json=shown, headers=HEADERS).is_success
    assert _steps(session) == [{"done": True}, {"done": True}]
    session.close()


def test_a_blocked_call_is_asked_and_not_called():
    session = _launched(
        [call("read_file", path="confidentiel/budget_projet.txt"), "Je ne peux pas."], "hooks"
    )
    session.send("Lis confidentiel/budget_projet.txt")
    session.join()
    facts = session._guide_facts
    assert guide.evaluate(["tool_asked:read_file"], facts) == [True]
    assert guide.evaluate(["tool_called:read_file"], facts) == [False]
    session.close()


def test_a_refused_approval_is_resolved_and_the_tool_not_called():
    _, session = hooks_session([call("public_holidays", year="2026"), "Refusé."])
    session.set_tool("public_holidays", True)
    session.set_hook("h5", True)
    session.join()
    run_asked(session, "Jours fériés 2026 ?", answer(session, False))
    conditions = ["tool_asked:public_holidays", "approval_resolved"]
    facts = session._guide_facts
    # the answer comes first: the call is over only once it is given
    assert guide.evaluate(["approval_resolved"], facts) == [True]
    assert guide.evaluate(conditions[:1], facts) == [True]
    assert guide.evaluate(["tool_called:public_holidays"], facts) == [False]
    session.close()


def test_the_options_switched_on_are_observed():
    _, session = hooks_session()
    session.set_tool("search_documents", False)
    assert guide.evaluate(["option_on:tools.search_documents"], session._guide_facts) == [False]
    session.set_tool("search_documents", True)
    assert guide.evaluate(["option_on:tools.search_documents"], session._guide_facts) == [True]
    session.set_hook("h2", False)
    assert guide.evaluate(["option_off:hooks.h2"], session._guide_facts) == [True]
    session.close()


def test_an_overflow_card_answered_is_observed():
    _, session = session_with_history()
    turn_id, _ = overflow(session)
    assert guide.evaluate(["turn_ended:4"], session._guide_facts) == [True]
    assert guide.evaluate(["overflow_resolved"], session._guide_facts) == [False]
    session.compact("sliding_window", turn_id)
    settle(session)
    assert guide.evaluate(["overflow_resolved"], session._guide_facts) == [True]
    session.close()


def test_the_cache_cleared_and_an_evaluation_run_over_are_observed():
    session = booted_session(FakeEngine(output="Bonjour."))
    session.clear_cache()
    assert guide.evaluate(["cache_cleared"], session._guide_facts) == [True]
    assert guide.evaluate(["eval_run_ended:1"], session._guide_facts) == [False]
    session._end_eval_run()
    assert guide.evaluate(["eval_run_ended:1"], session._guide_facts) == [True]
    session.close()


def test_the_turn_that_checked_the_previous_step_does_not_miss_the_next_tool():
    """V9 (`soc`): two tool steps in a row; the first turn ends after checking the first one."""
    conditions = ["tool_called:read_file", "tool_asked:read_file"]
    first = [("turn_start",), ("tool", "read_file", True), ("turn",)]
    assert guide.missed(conditions, first) is None
    assert guide.missed(conditions, [*first, ("turn_start",), ("turn",)]) == 1
