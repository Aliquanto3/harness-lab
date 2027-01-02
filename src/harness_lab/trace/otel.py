"""V1.2 story 16 (CAP-12): the OTLP export of a workshop run's tree, GenAI conventions.

Behind the `otel` extra (`opentelemetry-sdk`, `opentelemetry-exporter-otlp-proto-common`):
without it, `missing()` says why and nothing is built. The SDK makes the spans, the OTLP
encoder their protobuf (`ExportTraceServiceRequest`); HarnessLab's factory sends it
(`net.factory.create_client`, AD-15), never the SDK's exporter. Nothing is sent without a
`[otel] endpoint`, and only on the trainer's request (the « Exporter » button).

Conventions: OpenTelemetry GenAI semantic conventions (status Development), repository
`open-telemetry/semantic-conventions-genai` read on 2026-10-25 (commit 9ffc7e0 of 2026-10-21,
built on semantic-conventions v1.44.0); attribute names as in `opentelemetry-semantic-
conventions` 0.65b0. The run is an `invoke_workflow` span, a model call a `chat` inference
span, a search stage a `retrieval` span; the other stages and their parts are `INTERNAL` spans
with `harness_lab.*` attributes.

The main conversation (`encode_turn`, E-03): GenAI semantic conventions, repository
`open-telemetry/semantic-conventions-genai` (release v0.1.0; docs/gen-ai/, which the pages of
opentelemetry.io/docs/specs/semconv/gen-ai/ now redirect to, built on semantic-conventions
v1.46.0), read on 2026-12-19, status Development. A turn is an `invoke_agent` span (name
`{gen_ai.operation.name} {gen_ai.agent.name}`), its model calls `chat` spans, its tool calls
`execute_tool` spans (name `{gen_ai.operation.name} {gen_ai.tool.name}`). A sub-agent is an
`invoke_agent` span under the turn's, named after its own model (L3), with its own calls under
it. Same switch for
the content (`[otel] capture_content`), same sender, same endpoint as the workshop's.

Content: by default no text leaves (the conventions' default, and HarnessLab's journal rule:
the question, the passages, the prompts and the answers stay on the workstation). With
`[otel] capture_content = true` the run carries the question and the answer, a model call
its prompt and its answer (`gen_ai.input.messages`, `gen_ai.output.messages`, JSON strings).
Headers: `Content-Type`, HarnessLab's `User-Agent` and, when `[otel] auth_env` names one, the
collector's `Authorization`; never a cloud model's key.
"""

from __future__ import annotations

import importlib.util
import json
import os
from collections.abc import Sequence
from datetime import datetime
from typing import Any

import httpx

from harness_lab.messages import Message
from harness_lab.net.factory import create_client
from harness_lab.net.guard import NetworkBlocked
from harness_lab.trace.catalog import RagLabStep
from harness_lab.trace.envelope import Envelope
from harness_lab.trace.tree import Texts

SCHEMA = "https://opentelemetry.io/schemas/1.44.0"
SCOPE = "harness_lab.rag_lab"
WORKFLOW = "harness_lab.rag_lab"
TURN_SCOPE = "harness_lab.conversation"
AGENT = "harness-lab"
SUB_AGENT = "sub-agent"
TRACES_PATH = "/v1/traces"
# The stages that search the corpus: GenAI `retrieval` spans.
RETRIEVAL_KINDS = frozenset({"vector_search", "lexical_search"})
_MODULES = ("opentelemetry.sdk.trace", "opentelemetry.exporter.otlp.proto.common")


class ExportFailed(Exception):
    def __init__(self, reason_text: Message) -> None:
        super().__init__(str(reason_text))
        self.reason_text = reason_text


def missing() -> Message | None:
    """Why the export cannot be built (the extra is not installed), or `None`."""
    for name in _MODULES:
        try:
            found = importlib.util.find_spec(name) is not None
        except ModuleNotFoundError:
            found = False
        if not found:
            return Message("rag_lab.otel.missing", extra="otel")
    return None


def traces_url(endpoint: str) -> str:
    """The OTLP/HTTP traces URL: the endpoint as set when it already ends in `/v1/traces`,
    otherwise that path added (the `OTEL_EXPORTER_OTLP_ENDPOINT` rule)."""
    base = endpoint.rstrip("/")
    return base if base.endswith(TRACES_PATH) else base + TRACES_PATH


def _ns(moment: datetime | None) -> int | None:
    return int(moment.timestamp() * 1_000_000_000) if moment is not None else None


def _messages(role: str, text: str) -> str:
    """The conventions' message shape (`parts` of `type` « text »), as a JSON string: span
    attributes do not take structured values yet."""
    return json.dumps(
        [{"role": role, "parts": [{"type": "text", "content": text}]}], ensure_ascii=False
    )


def _attributes(node: RagLabStep, texts: Texts | None) -> tuple[str, Any, dict[str, Any]]:
    """The span's name, kind and attributes for one node of the tree."""
    from opentelemetry.trace import SpanKind

    attrs: dict[str, Any] = {"harness_lab.rag_lab.step.id": node.id}
    if node.duration_ms is not None:
        attrs["harness_lab.rag_lab.duration_ms"] = node.duration_ms
    if node.kind == "run":
        attrs |= {
            "gen_ai.operation.name": "invoke_workflow",
            "gen_ai.workflow.name": WORKFLOW,
            "harness_lab.rag_lab.run.id": node.id,
            "harness_lab.rag_lab.status": node.status,
        }
        if texts is not None and node.id in texts.inputs:
            attrs["gen_ai.input.messages"] = _messages("user", texts.inputs[node.id])
        if texts is not None and node.id in texts.outputs:
            attrs["gen_ai.output.messages"] = _messages("assistant", texts.outputs[node.id])
        return f"invoke_workflow {WORKFLOW}", SpanKind.INTERNAL, attrs
    if node.kind == "model_call":
        model = node.model or node.name
        local = node.provider in (None, "llama_cpp")
        attrs |= {
            "gen_ai.operation.name": "chat",
            "gen_ai.provider.name": node.provider or "llama_cpp",
            "gen_ai.request.model": model,
        }
        if node.status != "running":  # a call that never ended has no finish reason
            attrs["gen_ai.response.finish_reasons"] = [node.status]
        if node.input_tokens is not None:
            attrs["gen_ai.usage.input_tokens"] = node.input_tokens
        if node.output_tokens is not None:
            attrs["gen_ai.usage.output_tokens"] = node.output_tokens
        if texts is not None and node.id in texts.inputs:
            attrs["gen_ai.input.messages"] = _messages("user", texts.inputs[node.id])
        if texts is not None and node.id in texts.outputs:
            attrs["gen_ai.output.messages"] = _messages("assistant", texts.outputs[node.id])
        return f"chat {model}", SpanKind.INTERNAL if local else SpanKind.CLIENT, attrs
    attrs |= {
        "harness_lab.rag_lab.stage.kind": node.stage_kind or "",
        "harness_lab.rag_lab.stage.option": node.option or "",
        "harness_lab.rag_lab.status": node.status,
    }
    # A stage's tokens are its calls' sum: never `gen_ai.usage.*` here, which only the
    # inference spans carry (a backend that adds the spans up would count them twice).
    for key, value in (
        ("harness_lab.rag_lab.usage.input_tokens", node.input_tokens),
        ("harness_lab.rag_lab.usage.output_tokens", node.output_tokens),
        ("harness_lab.rag_lab.tokens", node.tokens),
    ):
        if value is not None:
            attrs[key] = value
    if node.kind == "stage" and node.stage_kind in RETRIEVAL_KINDS:
        attrs["gen_ai.operation.name"] = "retrieval"
        if node.option:
            attrs["gen_ai.data_source.id"] = node.option
        return f"retrieval {node.option or node.stage_kind}", SpanKind.INTERNAL, attrs
    return (
        node.name if node.kind == "part" else node.stage_kind or node.name,
        (SpanKind.INTERNAL),
        attrs,
    )


def encode(
    tree: RagLabStep, texts: Texts | None = None, *, service_version: str = ""
) -> tuple[bytes, int]:
    """The tree as an OTLP `ExportTraceServiceRequest` (protobuf) and its number of spans.
    `texts`: the opt-in content (`None`: none). Raises `ExportFailed` without the extra."""
    if (why := missing()) is not None:
        raise ExportFailed(why)
    from opentelemetry import trace
    from opentelemetry.trace import Status, StatusCode

    provider, memory, tracer = _tracer(SCOPE, service_version)
    fallback = _ns(tree.started_at) or 0

    def emit(node: RagLabStep, parent: Any) -> None:
        name, kind, attrs = _attributes(node, texts)
        start = _ns(node.started_at) or _ns(node.ended_at) or fallback
        context = trace.set_span_in_context(parent) if parent is not None else None
        span = tracer.start_span(
            name, context=context, kind=kind, attributes=attrs, start_time=start
        )
        if node.status in ("error", "cancelled", "too_long"):
            span.set_attribute("error.type", node.status)
            span.set_status(Status(StatusCode.ERROR))
        for child in node.children:
            emit(child, span)
        span.end(end_time=max(start, _ns(node.ended_at) or start))

    emit(tree, None)
    return _finish(provider, memory)


def _tracer(scope: str, service_version: str) -> tuple[Any, Any, Any]:
    """An in-memory provider and its tracer (the SDK makes the spans, nothing is exported)."""
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

    # Never the environment's resource (`OTEL_RESOURCE_ATTRIBUTES`): only these attributes.
    resource = Resource(
        {"service.name": "harness-lab", "service.version": service_version}, schema_url=SCHEMA
    )
    provider = TracerProvider(resource=resource)
    memory = InMemorySpanExporter()
    provider.add_span_processor(SimpleSpanProcessor(memory))
    return provider, memory, provider.get_tracer(scope, service_version, schema_url=SCHEMA)


def _finish(provider: Any, memory: Any) -> tuple[bytes, int]:
    from opentelemetry.exporter.otlp.proto.common.trace_encoder import encode_spans

    spans = memory.get_finished_spans()
    provider.shutdown()
    return encode_spans(spans).SerializeToString(), len(spans)


def turn_events(events: Sequence[Envelope], turn_id: str) -> list[Envelope]:
    """The events of turn `turn_id`, main conversation and sub-agents (`sub{n}`), from
    `turn_started` to `turn_ended`; empty while the turn is not over."""
    mine = [
        e
        for e in events
        if e.turn_id == turn_id
        and (e.context_id in (None, "main") or e.context_id.startswith("sub"))
    ]
    starts = [i for i, e in enumerate(mine) if e.kind == "turn_started"]
    if starts:  # a turn id can come back after a new conversation: the latest one only
        mine = mine[starts[-1] :]
    if not any(e.kind == "turn_started" for e in mine) or not any(
        e.kind == "turn_ended" for e in mine
    ):
        return []
    return mine


def turn_model(active: dict[str, Any] | None) -> dict[str, Any] | None:
    """The model a turn ran on, from the `active_model` its `turn_started` recorded (never
    the one loaded at export time), named as `encode_turn` reads it: a cloud entry's model
    and provider, a local model's id under `llama_cpp`."""
    if not active:
        return None
    if active.get("kind") == "cloud":
        return {"id": active.get("label") or active.get("id"), "provider": active.get("provider")}
    return {"id": active.get("id"), "provider": "llama_cpp"}


def encode_turn(
    events: Sequence[Envelope],
    *,
    model: dict[str, Any] | None = None,
    capture_content: bool = False,
    service_version: str = "",
) -> tuple[bytes, int]:
    """A finished turn of the main conversation (`turn_events`) as an OTLP
    `ExportTraceServiceRequest` and its number of spans: the turn (`invoke_agent`), under it
    a `chat` span per model call, an `execute_tool` span per tool call and an `invoke_agent`
    span per sub-agent, which holds its own calls. `model`: its `id`
    and `provider` (`llama_cpp` when unset). `capture_content`: the opt-in texts (the
    message and the MCP resources joined to it, the answer, a call's text, a tool's arguments
    and result); off, none leave.
    Raises `ExportFailed` without the extra."""
    if (why := missing()) is not None:
        raise ExportFailed(why)
    from opentelemetry import trace
    from opentelemetry.trace import SpanKind, Status, StatusCode

    model = model or {}
    model_name = model.get("id") or "unknown"
    provider_name = model.get("provider") or "llama_cpp"
    provider, memory, tracer = _tracer(TURN_SCOPE, service_version)
    first = events[0].ts
    started = next((e for e in events if e.kind == "turn_started"), events[0])
    ended = next(e for e in reversed(events) if e.kind == "turn_ended")
    fallback = _ns(first) or 0

    root_attrs: dict[str, Any] = {
        "gen_ai.operation.name": "invoke_agent",
        "gen_ai.agent.name": AGENT,
        # Conditionally required when the invocation is not nested: a turn never is.
        "gen_ai.agent.invocation.root": True,
        "gen_ai.request.model": model_name,
        "harness_lab.turn.id": str(started.turn_id),
        "harness_lab.turn.status": ended.payload.get("status", ""),
    }
    if ended.payload.get("duration_ms") is not None:
        root_attrs["harness_lab.duration_ms"] = ended.payload["duration_ms"]
    answer = ended.payload.get("text") or ""
    last_text = ""
    # L3: each sub-agent by its context, and its model when it is not the turn's.
    sub_begun = {e.context_id: e for e in events if e.kind == "subagent_started"}
    sub_ended = {e.context_id: e for e in events if e.kind == "subagent_ended"}
    subs = {ctx: turn_model(e.payload.get("model")) for ctx, e in sub_begun.items()}
    open_models: dict[str, Envelope] = {}
    # A tool call's events share its step (`{turn}.main.s{n}`): paired by it, never in order.
    open_tools: dict[tuple[str | None, str | None], Envelope] = {}
    finished: list[tuple[str | None, str, Any, dict[str, Any], int, int, bool]] = []

    for e in events:
        if e.kind == "model_call_started":
            open_models[e.call_id or ""] = e
        elif e.kind == "model_call_ended" and (begin := open_models.pop(e.call_id or "", None)):
            p = e.payload
            called = subs.get(e.context_id) or {"id": model_name, "provider": provider_name}
            attrs: dict[str, Any] = {
                "gen_ai.operation.name": "chat",
                "gen_ai.provider.name": called["provider"] or "llama_cpp",
                "gen_ai.request.model": called["id"] or "unknown",
                "gen_ai.response.finish_reasons": [str(p.get("stop_reason", ""))],
            }
            if p.get("prompt_tokens") is not None:
                attrs["gen_ai.usage.input_tokens"] = p["prompt_tokens"]
            if p.get("output_tokens") is not None:
                attrs["gen_ai.usage.output_tokens"] = p["output_tokens"]
            text = p.get("text") or ""
            if capture_content and text:
                attrs["gen_ai.output.messages"] = _messages("assistant", text)
            if text and not p.get("tool_calls") and e.context_id not in sub_begun:
                last_text = text
            local = attrs["gen_ai.provider.name"] == "llama_cpp"
            kind = SpanKind.INTERNAL if local else SpanKind.CLIENT
            bad = p.get("stop_reason") in ("error", "cancelled")
            if bad:
                attrs["error.type"] = str(p["stop_reason"])
            name = f"chat {attrs['gen_ai.request.model']}"
            finished.append((e.context_id, name, kind, attrs, _ns(begin.ts), _ns(e.ts), bad))
        elif e.kind == "tool_started":
            open_tools[(e.call_id, e.step_id)] = e
        elif e.kind == "tool_ended" and (begin := open_tools.pop((e.call_id, e.step_id), None)):
            p, name = e.payload, str(begin.payload.get("tool", ""))
            attrs = {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": name}
            if capture_content:
                attrs["gen_ai.tool.call.arguments"] = json.dumps(
                    begin.payload.get("arguments", {}), ensure_ascii=False
                )
                if p.get("result") is not None:
                    attrs["gen_ai.tool.call.result"] = str(p["result"])
            bad = p.get("status") != "ok"
            if bad:
                attrs["error.type"] = str(p.get("status"))
            span_name, kind = f"execute_tool {name}", SpanKind.INTERNAL
            finished.append((e.context_id, span_name, kind, attrs, _ns(begin.ts), _ns(e.ts), bad))

    if capture_content:
        if started.payload.get("message"):
            # S34: the resources joined to the message, as the first call received them.
            rendered = next((e for e in events if e.kind == "context_rendered"), None)
            joined = [
                s["text"]
                for s in (rendered.payload.get("segments", []) if rendered else [])
                if s["kind"] == "mcp_resource"
            ]
            root_attrs["gen_ai.input.messages"] = _messages(
                "user", "\n\n".join([*joined, started.payload["message"]])
            )
        if answer or last_text:
            root_attrs["gen_ai.output.messages"] = _messages("assistant", answer or last_text)
    start = _ns(started.ts) or fallback
    end = max(start, _ns(ended.ts) or start)
    root = tracer.start_span(
        f"invoke_agent {AGENT}", kind=SpanKind.INTERNAL, attributes=root_attrs, start_time=start
    )
    if ended.payload.get("status") not in ("completed", "blocked"):
        root.set_attribute("error.type", str(ended.payload.get("status")))
        root.set_status(Status(StatusCode.ERROR))
    context = trace.set_span_in_context(root)
    nested: dict[str | None, Any] = {}  # each sub-agent's span, its calls' parent
    for ctx, begin in sub_begun.items():
        attrs = {
            "gen_ai.operation.name": "invoke_agent",
            "gen_ai.agent.name": SUB_AGENT,
            "gen_ai.request.model": (subs[ctx] or {}).get("id") or model_name,
        }
        over = sub_ended.get(ctx)
        sub_status = over.payload.get("status") if over is not None else "cancelled"
        t0 = _ns(begin.ts) or start
        span = tracer.start_span(
            f"invoke_agent {SUB_AGENT}", context=context, attributes=attrs, start_time=t0
        )
        if sub_status != "completed":
            span.set_attribute("error.type", str(sub_status))
            span.set_status(Status(StatusCode.ERROR))
        nested[ctx] = trace.set_span_in_context(span)
        span.end(end_time=max(t0, _ns(over.ts) or t0) if over is not None else end)
    for ctx, name, kind, attrs, t0, t1, bad in finished:
        parent = nested.get(ctx, context)
        span = tracer.start_span(
            name, context=parent, kind=kind, attributes=attrs, start_time=t0 or start
        )
        if bad:
            span.set_status(Status(StatusCode.ERROR))
        span.end(end_time=max(t0 or start, t1 or t0 or start))
    root.end(end_time=end)
    return _finish(provider, memory)


def send(body: bytes, endpoint: str, auth_env: str | None = None) -> None:
    """POST the protobuf to the collector through the factory (AD-15: its host must be
    allowed; it is, once `[otel] endpoint` names it). Raises `ExportFailed`."""
    headers = {"Content-Type": "application/x-protobuf"}
    auth = os.environ.get(auth_env, "").strip() if auth_env else ""
    if auth:
        headers["Authorization"] = auth
    try:
        with create_client(timeout=10.0) as client:
            response = client.post(traces_url(endpoint), content=body, headers=headers)
    except NetworkBlocked as blocked:
        raise ExportFailed(Message("rag_lab.otel.blocked", cause=blocked)) from None
    except httpx.HTTPError as exc:
        raise ExportFailed(Message("rag_lab.otel.unreachable", cause=type(exc).__name__)) from None
    if response.status_code >= 300:
        raise ExportFailed(Message("rag_lab.otel.refused", status=response.status_code))
