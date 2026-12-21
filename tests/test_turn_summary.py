"""Story Q14: `turn_ended.summary`, what a turn called and read (amends AD-2).

Fake engines only: nothing touches the network.
"""

from __future__ import annotations

from test_cloud import GROQ_TEXT, Provider, _cloud_session
from test_cloud import _of as _cloud_of
from test_cloud import _turn as _cloud_turn
from test_compaction import payloads, session_with_history, settle
from test_rag import COVERED, build, place_model, rag_config, rag_session, turn_events
from test_tools import call, tool_session
from test_turn import _run

from harness_lab.tools.native import read_file
from harness_lab.trace.catalog import TurnEndedPayload, TurnSummaryPayload

EMPTY = {
    "model_calls": 0,
    "tool_calls": 0,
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


def test_a_cloud_turn_has_its_summary_next_to_its_cost():
    session = _cloud_session("groq", Provider(GROQ_TEXT))

    events = _cloud_turn(session, "Bonjour")

    ended = _cloud_of(events, "turn_ended")[0].payload
    assert ended["summary"] == EMPTY | {"model_calls": 1}
    assert "cost_in_usd" not in ended or ended["cost_in_usd"] >= 0  # priced or not, never lost


def test_a_compaction_turn_ends_with_the_one_summary_call_it_made():
    _, session = session_with_history(["ok", "ok", "ok", "Résumé."])
    from harness_lab.trace.journal import get_journal

    mark = get_journal().last_seq()
    session.compact("compaction")
    settle(session)

    ended = payloads(mark, "turn_ended")[-1]
    assert ended["summary"] == EMPTY | {"model_calls": 1}
    session.close()
