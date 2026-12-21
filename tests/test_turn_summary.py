"""Story Q14: `turn_ended.summary`, what a turn called and read (amends AD-2).

Fake engines only: nothing touches the network.
"""

from __future__ import annotations

import json

import pytest
from test_cloud import (
    GEMINI_TEXT,
    GEMINI_TOOL,
    GROQ_TEXT,
    GeminiProvider,
    Provider,
    _cloud_session,
    delta,
    sse,
)
from test_cloud import _of as _cloud_of
from test_cloud import _turn as _cloud_turn
from test_compaction import payloads, session_with_history, settle
from test_hooks import SECRET, hooks_session
from test_rag import COVERED, build, place_model, rag_config, rag_session, turn_events
from test_tools import call, tool_session
from test_turn import _run

from harness_lab import config
from harness_lab.tools.native import read_file
from harness_lab.trace.catalog import TurnEndedPayload, TurnSummaryPayload

EMPTY = {
    "model_calls": 0,
    "tool_calls": 0,
    "tool_blocked": 0,
    "rag_excerpts": 0,
    "rag_tokens": 0,
    "searches": 0,
    "search_tokens": 0,
    "files": [],
}


def test_an_old_log_without_summary_still_validates_and_reads_as_not_measured():
    old = TurnEndedPayload.model_validate({"status": "completed", "duration_ms": 12})
    assert old.summary is None  # « not measured », never zero
    assert TurnSummaryPayload().model_dump() == EMPTY


def test_the_summary_of_a_turn_is_validated_by_the_catalog():
    summary = {**EMPTY, "model_calls": 2, "files": [{"path": "corpus/a.md", "tokens": 5}]}
    parsed = TurnEndedPayload.model_validate({"status": "completed", "summary": summary})
    assert parsed.summary.files[0].path == "corpus/a.md" and parsed.summary.model_calls == 2


def test_a_plain_turn_counts_one_model_call_and_nothing_else():
    _, session = tool_session(["Bonjour !"])

    ended = _run(session, "Bonjour")["turn_ended"][0]

    assert ended["summary"] == EMPTY | {"model_calls": 1}


def test_an_agentic_turn_counts_its_calls_its_search_and_its_whole_file():
    _, session = tool_session(
        window=8192,
        outputs=[
            call("search_documents", query="astreinte"),
            call("read_file", path="corpus/astreinte.md"),
            "Voilà.",
        ],
    )
    session.set_tool("search_documents", True)

    events = _run(session, "Qui est d'astreinte ?")

    summary = events["turn_ended"][0]["summary"]
    results = [e["result"] for e in events["tool_ended"]]
    assert summary["model_calls"] == 3 and summary["tool_calls"] == 2
    assert summary["searches"] == 1 and summary["rag_excerpts"] == 0
    # The fake engine counts one token per byte: the tokens are those of what came back.
    assert summary["search_tokens"] == len(results[0].encode())
    assert [f["path"] for f in summary["files"]] == ["corpus/astreinte.md"]
    assert summary["files"][0]["tokens"] == len(read_file("corpus/astreinte.md").encode())
    TurnEndedPayload.model_validate(events["turn_ended"][0])


def test_a_refused_read_is_a_tool_call_but_not_a_file_read():
    _, session = tool_session(
        window=8192, outputs=[call("read_file", path="../harness-lab.toml"), "Non."]
    )

    summary = _run(session, "Lis ça")["turn_ended"][0]["summary"]

    assert summary["tool_calls"] == 1 and summary["files"] == []


def test_the_counters_start_again_at_each_turn():
    _, session = tool_session(["Un.", "Deux."])
    _run(session, "Un")

    summary = _run(session, "Deux")["turn_ended"][0]["summary"]

    assert summary == EMPTY | {"model_calls": 1}


def test_the_rag_brick_counts_its_excerpts_and_their_tokens(tmp_path):
    index = tmp_path / "rag_index.sqlite"
    build(index)
    place_model()
    session, _ = rag_session(rag_config(index))

    events = turn_events(COVERED, session)

    ended = next(e for e in events if e.kind == "turn_ended").payload
    ctx = next(e.payload for e in events if e.kind == "context_rendered")
    excerpts = [s for s in ctx["segments"] if s["kind"] == "rag_excerpt"]
    summary = ended["summary"]
    assert summary["model_calls"] == 1 and summary["tool_calls"] == 0
    assert summary["rag_excerpts"] == 3 and summary["searches"] == 0 and summary["files"] == []
    assert summary["rag_tokens"] == len("\n".join(s["text"] for s in excerpts).encode())
    session.close()


def test_a_local_model_has_a_summary_and_no_cost():
    _, session = tool_session(["Bonjour !"])

    ended = _run(session, "Bonjour")["turn_ended"][0]

    assert "cost_in_usd" not in ended and ended["summary"]["model_calls"] == 1


def test_two_cloud_turns_carry_their_calls_next_to_their_dollars():
    """Criterion 2: Gemini at 0.30 $ in, 2.50 $ out per million tokens (the preset). A plain
    turn (340 in, 5 out), then a tool turn (300 in, 8 out, then 340 in, 5 out)."""
    session = _cloud_session(
        "gemini",
        GeminiProvider(GEMINI_TEXT, GEMINI_TOOL, GEMINI_TEXT),
        bricks=("tools",),
    )

    plain = _cloud_of(_cloud_turn(session, "Bonjour"), "turn_ended")[0].payload
    agent = _cloud_of(_cloud_turn(session, "Quelle heure est-il ?"), "turn_ended")[0].payload

    assert plain["summary"] == EMPTY | {"model_calls": 1}
    assert plain["cost_in_usd"] == pytest.approx(0.000102)  # 340 × 0.30 / 1e6
    assert plain["cost_out_usd"] == pytest.approx(0.0000125)  # 5 × 2.50 / 1e6
    assert agent["summary"] == EMPTY | {"model_calls": 2, "tool_calls": 1}
    assert agent["cost_in_usd"] == pytest.approx(0.000192)  # 640 × 0.30 / 1e6
    assert agent["cost_out_usd"] == pytest.approx(0.0000325)  # 13 × 2.50 / 1e6
    session.close()


def test_a_cloud_call_billed_despite_its_error_is_counted_like_its_cost():
    error = {"error": {"message": "Internal error", "code": 500}}
    session = _cloud_session("gemini", GeminiProvider(sse(delta(content="Il est"), error)))

    ended = _cloud_of(_cloud_turn(session, "Quelle heure est-il ?"), "turn_ended")[0].payload

    assert ended["status"] == "error" and ended["cost_in_usd"] > 0
    assert ended["summary"]["model_calls"] == 1
    session.close()


def test_an_unpriced_cloud_turn_has_its_calls_and_no_dollars():
    settings = {"cloud": {"models": [{"id": "groq", "pricing": None, "impacts": None}]}}
    config.settings_path().parent.mkdir(parents=True, exist_ok=True)
    config.settings_path().write_text(json.dumps(settings), encoding="utf-8")
    session = _cloud_session("groq", Provider(GROQ_TEXT))

    ended = _cloud_of(_cloud_turn(session, "Bonjour"), "turn_ended")[0].payload

    assert ended["summary"] == EMPTY | {"model_calls": 1} and "cost_in_usd" not in ended
    session.close()


def test_a_call_blocked_by_a_hook_is_counted_apart_never_as_run():
    _, session = hooks_session([call("read_file", path=SECRET), "Je ne peux pas le lire."])

    summary = _run(session, "Quel est le budget du projet ?")["turn_ended"][0]["summary"]

    assert summary == EMPTY | {"model_calls": 2, "tool_blocked": 1}
    session.close()


def test_a_compaction_turn_ends_with_the_one_summary_call_it_made():
    _, session = session_with_history(["ok", "ok", "ok", "Résumé."])
    from harness_lab.trace.journal import get_journal

    mark = get_journal().last_seq()
    session.compact("compaction")
    settle(session)

    ended = payloads(mark, "turn_ended")[-1]
    assert ended["summary"] == EMPTY | {"model_calls": 1}
    session.close()
