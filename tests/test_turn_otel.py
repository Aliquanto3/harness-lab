"""E-03: a turn of the main conversation exported as OTLP spans (GenAI conventions).

The model is `FakeEngine` (one tool call, then the answer), the collector a fake OTLP/HTTP
server on the loopback. The span tests need the extra (`uv sync --extra otel`): skipped
without it; the refusals run everywhere.
"""

from __future__ import annotations

import json

import pytest
from fake_engine import FakeEngine, booted_session
from test_bricks import HEADERS, _client
from test_rag_lab_otel import Collector, attrs, decoded, otel_needed
from test_tools import QWEN, call
from test_turn import _run

from harness_lab.session.app_session import SendRefused
from harness_lab.trace.journal import get_journal

QUESTION = "Combien font 12 × 37 ?"
ANSWER = "Cela fait 444."
EXPRESSION = "12*37"


def played(**otel):
    engine = FakeEngine(
        outputs=[call("calculator", expression=EXPRESSION), ANSWER],
        template=QWEN.decode("utf-8"),
        architecture="qwen35",
    )
    session = booted_session(engine, values={"otel": otel})
    session.set_brick("tools", True)
    mark = get_journal().last_seq()
    _run(session, QUESTION)
    turn_id = next(e.turn_id for e in get_journal().events_since(mark) if e.kind == "turn_started")
    return session, turn_id


def spans_of(collector: Collector) -> dict:
    assert len(collector.requests) == 1
    path, headers, body = collector.requests[0]
    assert path == "/v1/traces"
    return {s.name: s for s in decoded(body)}


def everything(collector: Collector) -> str:
    return " ".join(
        json.dumps(attrs(s), ensure_ascii=False) for s in decoded(collector.requests[0][2])
    )


def test_turn_exports_one_root_one_model_span_per_call_one_tool_span():
    otel_needed()
    with Collector() as collector:
        session, turn_id = played(endpoint=collector.url)
        sent = session.export_turn_otel(turn_id)
        spans = spans_of(collector)
    assert sent == {"turn_id": turn_id, "spans": 4, "endpoint": collector.url}
    # two model calls (the tool call, then the answer) and the calculator, under the turn
    names = [s.name for s in decoded(collector.requests[0][2])]
    assert sorted(names) == [
        "chat fake",
        "chat fake",
        "execute_tool calculator",
        "invoke_agent harness-lab",
    ]
    root = spans["invoke_agent harness-lab"]
    assert attrs(root)["gen_ai.operation.name"] == "invoke_agent"
    assert attrs(root)["gen_ai.agent.name"] == "harness-lab"
    assert attrs(root)["gen_ai.agent.invocation.root"] is True
    assert attrs(root)["harness_lab.turn.id"] == turn_id
    assert attrs(root)["harness_lab.turn.status"] == "completed"
    assert root.parent_span_id == b""
    tool = spans["execute_tool calculator"]
    assert attrs(tool)["gen_ai.operation.name"] == "execute_tool"
    assert attrs(tool)["gen_ai.tool.name"] == "calculator"
    chats = [s for s in decoded(collector.requests[0][2]) if s.name.startswith("chat ")]
    assert len(chats) == 2
    for span in (tool, *chats):
        assert span.parent_span_id == root.span_id
        assert span.trace_id == root.trace_id
    for chat in chats:
        a = attrs(chat)
        assert a["gen_ai.operation.name"] == "chat"
        assert a["gen_ai.provider.name"] == "llama_cpp"
        assert a["gen_ai.response.finish_reasons"] == ["stop"]
        assert a["gen_ai.usage.input_tokens"] > 0 and a["gen_ai.usage.output_tokens"] > 0


def test_no_text_leaves_by_default():
    otel_needed()
    with Collector() as collector:
        session, turn_id = played(endpoint=collector.url)
        session.export_turn_otel(turn_id)
        text = everything(collector)
    for secret in (QUESTION, ANSWER, EXPRESSION, "444"):
        assert secret not in text
    assert "gen_ai.input.messages" not in text and "gen_ai.tool.call" not in text
    assert "gen_ai.output.messages" not in text


def test_content_travels_only_when_asked():
    otel_needed()
    with Collector() as collector:
        session, turn_id = played(endpoint=collector.url, capture_content=True)
        session.export_turn_otel(turn_id)
        spans = spans_of(collector)
    root = attrs(spans["invoke_agent harness-lab"])
    assert json.loads(root["gen_ai.input.messages"]) == [
        {"role": "user", "parts": [{"type": "text", "content": QUESTION}]}
    ]
    assert json.loads(root["gen_ai.output.messages"]) == [
        {"role": "assistant", "parts": [{"type": "text", "content": ANSWER}]}
    ]
    tool = attrs(spans["execute_tool calculator"])
    assert json.loads(tool["gen_ai.tool.call.arguments"]) == {"expression": EXPRESSION}
    assert "444" in tool["gen_ai.tool.call.result"]


def test_nothing_is_sent_without_a_request_or_an_endpoint():
    otel_needed()
    with Collector() as collector:
        session, turn_id = played(endpoint=collector.url)  # played, never exported
        assert collector.requests == []
    session, turn_id = played()  # no endpoint: refused, nothing built
    with pytest.raises(SendRefused) as refused:
        session.export_turn_otel(turn_id)
    assert refused.value.reason_text.key == "rag_lab.otel.unset"


def test_unknown_or_unfinished_turn_is_refused():
    otel_needed()
    with Collector() as collector:
        session, _ = played(endpoint=collector.url)
        with pytest.raises(SendRefused) as refused:
            session.export_turn_otel("t-nope")
        assert refused.value.reason_text.key == "rag_lab.otel.no_turn"
        assert collector.requests == []


def test_route_exports_and_refuses_with_409():
    otel_needed()
    with Collector() as collector:
        session, turn_id = played(endpoint=collector.url)
        client = _client(session)
        missing = client.post("/api/otel/turn/export", json={"turn_id": "t-nope"}, headers=HEADERS)
        assert missing.status_code == 409 and "Aucun tour" in missing.json()["detail"]
        done = client.post("/api/otel/turn/export", json={"turn_id": turn_id}, headers=HEADERS)
        assert done.status_code == 200 and done.json()["spans"] == 4
        assert len(collector.requests) == 1


def test_model_is_the_one_the_turn_ran_on_not_the_one_loaded_at_export():
    otel_needed()
    with Collector() as collector:
        session, turn_id = played(endpoint=collector.url)
        # a cloud model chosen after the turn: the export still names the turn's model
        session.active_model = lambda: {"id": "c", "label": "gpt-x", "kind": "cloud"}
        session._rag_lab_model_info = lambda: {"id": "gpt-x", "provider": "openai"}
        session.export_turn_otel(turn_id)
        spans = decoded(collector.requests[0][2])
    chats = [s for s in spans if s.name.startswith("chat ")]
    assert [s.name for s in chats] == ["chat fake", "chat fake"]
    for chat in chats:
        assert attrs(chat)["gen_ai.provider.name"] == "llama_cpp"
        assert attrs(chat)["gen_ai.request.model"] == "fake"
        assert chat.kind == 1  # SPAN_KIND_INTERNAL: a local model, no remote call


def test_tool_in_error_is_an_error_span():
    otel_needed()
    engine = FakeEngine(
        outputs=[call("calculator", expression="1/0"), ANSWER],
        template=QWEN.decode("utf-8"),
        architecture="qwen35",
    )
    with Collector() as collector:
        session = booted_session(engine, values={"otel": {"endpoint": collector.url}})
        session.set_brick("tools", True)
        mark = get_journal().last_seq()
        _run(session, QUESTION)
        events = get_journal().events_since(mark)
        turn_id = next(e.turn_id for e in events if e.kind == "turn_started")
        status = next(e.payload["status"] for e in events if e.kind == "tool_ended")
        session.export_turn_otel(turn_id)
        spans = spans_of(collector)
    assert status != "ok"
    tool = spans["execute_tool calculator"]
    assert attrs(tool)["error.type"] == status
    assert tool.status.code == 2  # STATUS_CODE_ERROR
    assert "error.type" not in attrs(spans["invoke_agent harness-lab"])  # the turn went on
