"""L2: the model target of a render and a call (`session/targets.py`, AD-8, AD-11, AD-26).

The local model is a `FakeEngine`; every cloud engine is the real adapter on an
`httpx.MockTransport`: nothing leaves the machine.
"""

from __future__ import annotations

import json
from dataclasses import replace

import httpx
import pytest
from fake_engine import FakeEngine
from pydantic import SecretStr
from test_cloud import SENTINEL, Provider, _journal_text, _no_sentinel, delta, sse
from test_subagent import RESULT, TASK, delegation, of, run, status
from test_tools import QWEN, _segments

from harness_lab import config
from harness_lab.models.cloud_base import CallCost, record_spend
from harness_lab.models.engine import CancelToken
from harness_lab.session.app_session import AppSession, ValueRefused, _SubContext
from harness_lab.session.targets import ACTIVE, ModelTarget, parse_target
from harness_lab.tools.parser import ToolCall
from harness_lab.tools.registry import ToolSpec
from harness_lab.trace.scope import scoped

WHY = "session.targets.unavailable"


def tool(name: str, call_id: str, **arguments: str) -> bytes:
    function = {"name": name, "arguments": json.dumps(arguments)}
    return sse(
        delta(tool_calls=[{"index": 0, "id": call_id, "function": function}]),
        {**delta("tool_calls"), "usage": {"prompt_tokens": 900, "completion_tokens": 20}},
    )


def said(text: str) -> bytes:
    usage = {"prompt_tokens": 1000, "completion_tokens": 50}
    return sse(delta(content=text), {**delta("stop"), "usage": usage})


class Clouds:
    """One scripted provider per cloud model; keeps the engines the session opened."""

    def __init__(self, **providers: Provider) -> None:
        self.providers = providers
        self.opened: list[tuple[str, object]] = []

    def factory(self, entry, key):  # noqa: ANN001, ANN201
        engine = self.providers[entry.id].factory(entry, key)
        self.opened.append((entry.id, engine))
        return engine

    def closed(self) -> list[bool]:
        return [engine._client.is_closed for _, engine in self.opened]  # type: ignore[attr-defined]

    def bodies(self, model_id: str) -> list[dict]:
        return [json.loads(r.content) for r in self.providers[model_id].requests]


def key_for(*model_ids: str, secret: str = SENTINEL) -> None:
    cfg = config.load_config()
    for model_id in model_ids:
        entry = cfg.cloud_model(model_id)
        config.write_api_key(entry.id, entry.host, SecretStr(secret))


@pytest.fixture
def opened():
    """The sessions a test opens, closed after it, failed or not."""
    sessions: list[AppSession] = []
    yield sessions
    for session in sessions:
        session.close()


def local_session(opened, outputs: list[str], clouds: Clouds) -> tuple[FakeEngine, AppSession]:
    engine = FakeEngine(outputs=outputs, template=QWEN.decode("utf-8"), architecture="qwen35")
    session = AppSession(
        config.load_config(),
        engine_factory=lambda path, n_ctx: engine,
        cloud_factory=clouds.factory,
    )
    opened.append(session)
    session.boot("fake.gguf").result()
    for brick in ("tools", "subagent"):
        session.set_brick(brick, True)
    session.join()
    return engine, session


def cloud(session: AppSession, model_id: str) -> ModelTarget:
    return parse_target(session.cfg, f"cloud:{model_id}")


# ---------- parse_target ----------


def test_parse_target_names_the_three_kinds():
    cfg = config.load_config()
    assert parse_target(cfg, "active") is ACTIVE
    assert ACTIVE == ModelTarget("active", "active", None)
    assert parse_target(cfg, "cloud:mistral") == ModelTarget(
        "cloud:mistral", "cloud", cfg.cloud_model("mistral")
    )
    ref = "C:/models/a:b.gguf"  # only the first colon separates
    assert parse_target(cfg, f"local:{ref}") == ModelTarget(f"local:{ref}", "local")


@pytest.mark.parametrize("target_id", ["", "cloud", "cloud:", "cloud:inconnu", "local:", "autre:x"])
def test_parse_target_refuses_an_unknown_id(target_id):
    with pytest.raises(ValueError, match="unknown model target"):
        parse_target(config.load_config(), target_id)


# ---------- criterion 1: nothing changes without a target ----------


def test_by_default_the_sub_agent_keeps_the_active_engine(opened):
    clouds = Clouds(mistral=Provider(said("Jamais.")))
    key_for("mistral")
    engine, session = local_session(opened, [delegation(), RESULT, "Voilà."], clouds)

    events = run(session, "Quelles décisions ?")

    assert _SubContext("sub1", TASK, "", ()).target is ACTIVE
    assert session.build_turn_state().target is ACTIVE
    assert len(engine.calls) == 3 and (engine.snapshots, engine.restores) == (1, 1)
    assert clouds.opened == [] and status(events) == "completed"


# ---------- criterion 2: a local main context, a cloud sub-agent ----------


def test_a_cloud_sub_agent_under_a_local_model(opened):
    provider = Provider(tool("read_file", "p1", path="notes_reunion.txt"), said(RESULT))
    clouds = Clouds(mistral=provider)
    key_for("mistral")
    engine, session = local_session(opened, [delegation(), "Voilà."], clouds)
    session._subagent_target = cloud(session, "mistral")

    events = run(session, "Quelles décisions ?")

    # The sub-agent's two calls left in chat format, the main one's two stayed local.
    first, second = clouds.bodies("mistral")
    assert first["model"] == "mistral-small-latest" and first["max_tokens"] == 512
    assert [m["role"] for m in first["messages"]] == ["system", "user"]
    assert first["messages"][1]["content"] == TASK
    assert [t["function"]["name"] for t in first["tools"]] == ["read_file"]
    assert [m["role"] for m in second["messages"]] == ["system", "user", "assistant", "tool"]
    assert len(engine.calls) == 2
    assert [name for name, _ in clouds.opened] == ["mistral"]  # one engine for both calls
    # Traced under the sub-agent, the key masked (AD-15).
    requests = of(events, "outbound_request")
    assert [(e.context_id, e.payload["origin"]) for e in requests] == [("sub1", "model")] * 2
    _no_sentinel(_journal_text())
    # Its cost is the turn's, and the session's.
    expected_in, expected_out = 1900 * 0.15e-6, 70 * 0.60e-6
    for kind in ("subagent_ended", "turn_ended"):
        (ended,) = of(events, kind)
        assert ended.payload["cost_in_usd"] == pytest.approx(expected_in)
        assert ended.payload["cost_out_usd"] == pytest.approx(expected_out)
    assert session._finops_spent() == pytest.approx(expected_in + expected_out)
    # The main context: rendered locally, without a copy of the engine's state.
    assert all("body" not in e.payload for e in of(events, "context_reconciled", "main"))
    for rendered in of(events, "context_rendered", "main"):
        assert rendered.payload.get("body") is None
        assert rendered.payload["window"] == session._window
    (result,) = _segments(of(events, "context_rendered", "main")[1].payload, "subagent_result")
    assert result["text"] == RESULT
    assert (engine.snapshots, engine.restores) == (0, 0)
    assert of(events, "prefix_not_reused") == []  # the main context never left the cache
    (sub_ended,) = of(events, "subagent_ended")
    assert sub_ended.payload["status"] == "completed" and sub_ended.payload["calls"] == 2
    assert sub_ended.payload.get("state_saved_bytes") is None
    assert status(events) == "completed"


@pytest.mark.parametrize(
    ("model_id", "window", "source", "reserve"),
    [
        ("mistral", 131072, "native", 512),  # its `context`, never the configured window
        ("groq", 4000, "tpm", 1536),  # half its `tpm`; it always reasons
    ],
)
def test_the_sub_context_gauge_is_its_targets(opened, model_id, window, source, reserve):
    clouds = Clouds(**{model_id: Provider(said(RESULT))})
    key_for(model_id)
    _, session = local_session(opened, [delegation(), "Voilà."], clouds)
    session._subagent_target = cloud(session, model_id)

    events = run(session, "Quelles décisions ?")

    figures = (window, source, reserve)
    for kind in ("context_rendered", "context_reconciled"):
        (sub,) = of(events, kind, "sub1")
        p = sub.payload
        assert (p["window"], p["window_source"], p["reserve"]) == figures
    (sent,) = clouds.bodies(model_id)
    assert sent["max_tokens"] == reserve
    main = of(events, "context_rendered", "main")[0].payload
    assert (main["window"], main["reserve"]) == (session._window, 512)
    assert session._window != window
    # The ratio learned is the target's, for sub-agents only (AD-4).
    assert list(session._ratios) == [f"{model_id}#sub"]


def test_a_declared_window_is_the_targets_window(opened):
    _, session = local_session(opened, ["Voilà."], Clouds())
    entry = session.cfg.cloud_model("mistral").model_copy(update={"window": 32000})
    assert session._target_window(ModelTarget("cloud:mistral", "cloud", entry)) == (
        32000,
        "override",
    )
    assert session._target_window(ACTIVE) == (session._window, session._window_source)


def test_an_active_cloud_model_and_another_cloud_target(opened):
    clouds = Clouds(
        groq=Provider(tool("delegate", "p1", task=TASK), said("Voilà.")),
        mistral=Provider(said(RESULT)),
    )
    key_for("groq", "mistral")
    session = AppSession(config.load_config(), cloud_factory=clouds.factory)
    opened.append(session)
    session.boot_cloud(session.cfg.cloud_model("groq")).result()  # no local model at all
    for brick in ("tools", "subagent"):
        session.set_brick(brick, True)
    session.join()
    session._subagent_target = cloud(session, "mistral")

    events = run(session, "Quelles décisions ?")

    assert status(events) == "completed"
    assert [b["model"] for b in clouds.bodies("groq")] == ["openai/gpt-oss-120b"] * 2
    (sub,) = clouds.bodies("mistral")
    assert (sub["model"], sub["max_tokens"]) == ("mistral-small-latest", 512)
    assert sub["messages"][1]["content"] == TASK
    assert set(session._ratios) == {"groq", "mistral#sub"}
    reconciled = of(events, "context_reconciled", "main")
    assert [e.payload["window"] for e in reconciled] == [4000, 4000]
    (ended,) = of(events, "turn_ended")
    costs = 1900 * 0.33e-6 + 1000 * 0.15e-6
    assert ended.payload["cost_in_usd"] == pytest.approx(costs)


def test_a_target_needs_no_model_loaded(opened):
    clouds = Clouds(mistral=Provider(said("Bonjour.")))
    key_for("mistral")
    session = AppSession(config.load_config(), cloud_factory=clouds.factory)
    opened.append(session)
    target = cloud(session, "mistral")

    state = session.build_turn_state()
    with scoped(context_id="main", step_id="t1.main.s1", call_id="t1.main.c1"):
        rendered, payload = session._render(state, "Salut", "t1.main.c1", target=target)
        out = session._call_model(rendered, CancelToken(), (), payload["reserve"], target=target)

    assert (out.status, out.text) == ("completed", "Bonjour.")
    assert clouds.bodies("mistral")[0]["messages"] == [{"role": "user", "content": "Salut"}]
    assert session._target_available(ACTIVE)[0] is False
    with pytest.raises(ValueRefused):
        session._target_model(ACTIVE)


def test_the_same_cloud_model_shares_the_active_engine(opened):
    clouds = Clouds(mistral=Provider(said("Bonjour.")))
    key_for("mistral")
    session = AppSession(config.load_config(), cloud_factory=clouds.factory)
    opened.append(session)
    session.boot_cloud(session.cfg.cloud_model("mistral")).result()

    engine, caps, entry = session._target_engine(cloud(session, "mistral"))

    assert engine is session._engine and caps is session._caps and entry is session._cloud
    assert len(clouds.opened) == 1 and session._aux_engines == {}


def test_the_same_cloud_model_keeps_the_window_configured_for_it(opened):
    clouds = Clouds(
        mistral=Provider(tool("delegate", "p1", task=TASK), said(RESULT), said("Voilà."))
    )
    key_for("mistral")
    session = AppSession(config.load_config(), cloud_factory=clouds.factory)
    opened.append(session)
    session.boot_cloud(session.cfg.cloud_model("mistral")).result()
    for brick in ("tools", "subagent"):
        session.set_brick(brick, True)
    session.set_context_window(8192)
    session.join()
    session._subagent_target = cloud(session, "mistral")

    events = run(session, "Quelles décisions ?")

    figures = [
        (e.payload["window"], e.payload["window_source"]) for e in of(events, "context_rendered")
    ]
    assert figures == [(8192, "configured")] * 3
    assert len(clouds.opened) == 1


def test_target_model_names_the_model_called(opened):
    _, session = local_session(opened, ["Voilà."], Clouds())
    active = session._target_model(ACTIVE)
    assert (active.id, active.hosting) == ("fake", "local")
    other = session._target_model(cloud(session, "mistral"))
    assert (other.id, other.label, other.hosting, other.kind) == (
        "mistral",
        "mistral-small-latest",
        "network",
        "cloud",
    )


def test_the_reasoning_goes_back_in_the_targets_format(opened):
    _, session = local_session(opened, ["Voilà."], Clouds())
    off = session.build_turn_state()
    on = replace(off, effective=off.effective | {"reasoning"})
    mistral, groq = cloud(session, "mistral"), cloud(session, "groq")

    assert session._targeted(off, ACTIVE) is off
    assert session._targeted(on, mistral).resend == "content_blocks"
    assert session._targeted(off, mistral).resend is None
    assert session._targeted(on, groq).resend is None  # declared `resend = false`
    assert session._targeted(session._targeted(on, mistral), ACTIVE) == on
    # The reserve follows the model called: on demand, or at every answer (AD-9).
    assert session._reserve_of(session._targeted(on, mistral)) == 1536
    assert session._reserve_of(session._targeted(off, mistral)) == 512
    assert session._reserve_of(session._targeted(off, groq)) == 1536


def test_a_text_is_counted_for_the_model_that_reads_it(opened):
    _, session = local_session(opened, ["Voilà."], Clouds())
    target = cloud(session, "mistral")
    session._ratios["mistral"] = 1.5
    assert session._count_tokens("x" * 40) == (40, False)  # the fake tokenizer: one a byte
    assert session._count_tokens("x" * 40, target=target) == (10, True)
    assert session._count_tokens("x" * 40, uncapped=True, target=target) == (15, True)
    limit = session.cfg.tool_result_max_tokens
    text = "x" * (limit + 1)  # too long for the local model, short for the target
    assert session._bound_result(text)[1] is not None
    assert session._bound_result(text, target=target) == (text, None)


def test_a_sub_agents_tool_result_is_cut_for_its_target(opened):
    """The same reply, too long for the local model and short for the target, run through
    `_run_tool` for each of them."""
    _, session = local_session(opened, ["Voilà."], Clouds())
    text = "x" * (session.cfg.tool_result_max_tokens + 1)
    spec = ToolSpec(
        name="long_reply",
        run=lambda: text,
        params={},
        component="tools.long_reply",
        network=True,
        preview=lambda: {"method": "GET", "url": "https://exemple.test/", "body": ""},
        label_text="Réponse longue",
        description="Une réponse longue.",
    )
    session._registry.add([spec])
    state = session.build_turn_state()

    def reply(target: ModelTarget) -> str:
        call, state_for = ToolCall("long_reply", {}, ""), session._targeted(state, target)
        with scoped(turn_id="t1", context_id="sub1"):
            ran = session._run_tool(call, spec, state_for, CancelToken(), [], "t1.sub1.s1", "tools")
        assert ran is not None
        return ran[0]

    assert reply(cloud(session, "mistral")) == text
    assert reply(ACTIVE) != text


# ---------- criterion 3: what cannot be called ----------


def unavailable(session: AppSession, target: ModelTarget) -> str:
    available, reason = session._target_available(target)
    assert available is False and reason is not None
    return reason.key


def test_a_target_without_key_is_refused_then_available(opened):
    clouds = Clouds(mistral=Provider(said("Jamais.")))
    _, session = local_session(opened, ["Voilà."], clouds)
    target = cloud(session, "mistral")

    assert unavailable(session, target) == f"{WHY}.no_key"
    assert session._text(session._target_available(target)[1]) == (
        "Clé manquante pour Mistral AI : enregistrez-la dans l'onglet LLM de la page Modèles "
        "pour utiliser « mistral-small-latest »."
    )
    with pytest.raises(ValueRefused):
        session._target_engine(target)
    key_for("mistral")
    assert session._target_available(target) == (True, None)
    assert clouds.opened == [] and clouds.providers["mistral"].requests == []


def test_a_disabled_cloud_model_is_refused(opened):
    config.settings_path().parent.mkdir(parents=True, exist_ok=True)
    models = [{"id": "mistral", "enabled": False}]
    config.settings_path().write_text(json.dumps({"cloud": {"models": models}}), encoding="utf-8")
    clouds = Clouds(mistral=Provider(said("Jamais.")))
    _, session = local_session(opened, ["Voilà."], clouds)
    target = cloud(session, "mistral")
    config.write_api_key("mistral", target.entry.host, SecretStr(SENTINEL))

    assert unavailable(session, target) == f"{WHY}.disabled"
    assert clouds.opened == []


def test_a_local_target_is_refused(opened):
    _, session = local_session(opened, ["Voilà."], Clouds())
    target = parse_target(session.cfg, "local:autre.gguf")

    assert unavailable(session, target) == f"{WHY}.two_local"
    for refused in (session._target_engine, session._target_model):
        with pytest.raises(ValueRefused):
            refused(target)
    with pytest.raises(ValueRefused):
        session._render(session.build_turn_state(), "Salut", None, target=target)


def test_a_priced_target_is_refused_at_the_spending_cap(opened):
    _, session = local_session(opened, ["Voilà."], Clouds())
    key_for("mistral")
    target = cloud(session, "mistral")
    cap = session.cfg.max_session_usd
    record_spend(CallCost(cap - 0.01, 0.0, "api"), 0.86)
    assert session._target_available(target) == (True, None)
    record_spend(CallCost(0.01, 0.0, "api"), 0.86)
    assert unavailable(session, target) == f"{WHY}.budget"
    free = ModelTarget("cloud:mistral", "cloud", target.entry.model_copy(update={"pricing": None}))
    assert session._target_available(free) == (True, None)


def test_a_delegation_to_an_unavailable_target_sends_nothing_and_the_turn_goes_on(opened):
    clouds = Clouds(mistral=Provider(said("Jamais.")))
    engine, session = local_session(opened, [delegation(), "Voilà."], clouds)
    session._subagent_target = cloud(session, "mistral")

    events = run(session, "Quelles décisions ?")

    assert clouds.opened == [] and of(events, "outbound_request") == []
    (ended,) = of(events, "subagent_ended")
    assert (ended.payload["status"], ended.payload["calls"]) == ("error", 0)
    (error,) = of(events, "harness_error")
    assert error.context_id == "sub1"
    assert error.payload["cause"].startswith("Clé manquante pour Mistral AI")
    assert (
        "Clé manquante pour Mistral AI" in of(events, "tool_ended", "main")[0].payload["error_text"]
    )
    assert len(engine.calls) == 2 and status(events) == "completed"


# ---------- criterion 4: the engines opened for a target are closed ----------


def delegated(opened, *answers) -> tuple[Clouds, AppSession]:
    clouds = Clouds(mistral=Provider(*(answers or (said(RESULT),))))
    key_for("mistral")
    _, session = local_session(opened, [delegation(), "Voilà."], clouds)
    session._subagent_target = cloud(session, "mistral")
    run(session, "Quelles décisions ?")
    assert list(session._aux_engines) == ["cloud:mistral"]
    assert clouds.closed() == [False]
    return clouds, session


def _reset(session: AppSession) -> None:
    session.reset()


def _language(session: AppSession) -> None:
    session.clear_conversation()
    assert session._aux_engines  # a new conversation keeps them
    session.set_language("en")


def _model(session: AppSession) -> None:
    session.boot("autre.gguf").result()


@pytest.mark.parametrize("change", [_reset, _language, _model, AppSession.close])
def test_the_engines_of_targets_are_closed(opened, change):
    clouds, session = delegated(opened)
    change(session)
    assert clouds.closed() == [True] and session._aux_engines == {}


def test_a_target_is_opened_again_after_a_reset(opened):
    clouds, session = delegated(opened)
    session.reset()
    session._target_engine(cloud(session, "mistral"))
    assert clouds.closed() == [True, False]


def test_an_engine_that_cannot_close_does_not_stop_the_reset(opened):
    clouds, session = delegated(opened)

    class Stuck:
        def close(self) -> None:
            raise RuntimeError("bloqué")

    session._aux_engines = {"cloud:autre": Stuck()} | session._aux_engines
    session.reset()
    assert clouds.closed() == [True] and session._aux_engines == {}
    assert session.state == "idle"


def test_a_refused_call_leaves_an_engine_the_reset_closes(opened):
    refusal = httpx.Response(500, json={"error": {"message": "panne"}})
    clouds, session = delegated(opened, refusal)
    session.reset()
    assert clouds.closed() == [True]


def test_stop_during_the_sub_agents_cloud_call(opened):
    key_for("mistral")
    clouds = Clouds()

    class Stopping(Provider):
        def __call__(self, request):  # noqa: ANN001, ANN204
            assert session.stop() is True  # « Arrêter » while the call is under way
            return super().__call__(request)

    clouds.providers["mistral"] = Stopping(said(RESULT))
    engine, session = local_session(opened, [delegation(), "Jamais."], clouds)
    session._subagent_target = cloud(session, "mistral")

    events = run(session, "Quelles décisions ?")

    assert status(events) == "cancelled" and session.state == "idle"
    assert of(events, "subagent_ended")[0].payload["status"] == "cancelled"
    assert len(engine.calls) == 1 and len(clouds.bodies("mistral")) == 1
    session.close()
    assert clouds.closed() == [True]


def test_a_key_typed_or_removed_meanwhile_is_followed(opened):
    clouds, session = delegated(opened)
    target = cloud(session, "mistral")
    key_for("mistral", secret="sk_NOUVELLE_CLE_abcdef")

    engine, _, _ = session._target_engine(target)

    assert len(clouds.opened) == 1  # the same engine, the new key
    assert engine._headers()["Authorization"] == "Bearer sk_NOUVELLE_CLE_abcdef"
    config.api_keys_path().unlink()
    with pytest.raises(ValueRefused):
        session._target_engine(target)


def test_a_key_removed_between_two_calls_fails_the_delegation_with_its_reason(opened):
    key_for("mistral")
    clouds = Clouds()

    class Removing(Provider):
        def __call__(self, request):  # noqa: ANN001, ANN204
            config.api_keys_path().unlink()  # the key removed while the first call is under way
            return super().__call__(request)

    provider = Removing(tool("read_file", "p1", path="notes_reunion.txt"), said("Jamais."))
    clouds.providers["mistral"] = provider
    engine, session = local_session(opened, [delegation(), "Voilà."], clouds)
    session._subagent_target = cloud(session, "mistral")

    events = run(session, "Quelles décisions ?")

    assert len(provider.requests) == 1
    (error,) = of(events, "harness_error")
    assert error.payload["message_text"].startswith("Clé manquante pour Mistral AI")
    (ended,) = of(events, "tool_ended", "main")
    assert "Clé manquante pour Mistral AI" in ended.payload["error_text"]
    assert len(engine.calls) == 2 and status(events) == "completed"


def test_an_entry_read_anew_opens_its_own_engine(opened):
    """A provider's list read again changes an entry (host, prices): the engine opened for the
    former one never gets the new one's key."""
    clouds, session = delegated(opened)
    former = cloud(session, "mistral")
    entry = former.entry.model_copy(update={"base_url": "https://autre.test/v1"})
    config.write_api_key(entry.id, entry.host, SecretStr("sk_AUTRE_HOTE_abcdef"))

    engine, _, _ = session._target_engine(replace(former, entry=entry))

    assert clouds.closed() == [True, False]
    assert engine.entry.host == "autre.test"
    assert clouds.opened[0][1]._headers()["Authorization"] == f"Bearer {SENTINEL}"


def test_a_reset_forgets_the_sub_agents_target_and_its_undo_gives_it_back(opened):
    _, session = delegated(opened)
    target = session._subagent_target
    session.reset()
    assert session._subagent_target == ACTIVE
    session.undo_erase()
    assert session._subagent_target == target
