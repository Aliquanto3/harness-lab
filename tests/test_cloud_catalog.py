"""Cloud model lists (C2): one reader per format, the saved list, failures, no key leaking."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from pydantic import SecretStr

from harness_lab import config
from harness_lab.models import cloud_catalog
from harness_lab.models.cloud_catalog import CatalogModel, read_catalog, refresh_catalog
from harness_lab.trace.journal import get_journal

FIXTURES = Path(__file__).parent / "fixtures" / "cloud_catalog"
KEY = SecretStr("sk-test-SECRETKEY-0123456789")
NOW = datetime(2026, 12, 18, 9, 12, tzinfo=UTC)


def _json(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def _provider(provider_id: str) -> config.CloudProvider:
    provider = config.load_config().cloud_provider(provider_id)
    assert provider is not None
    return provider


class Server:
    """A fake provider: counts the requests, answers `responder(request)`."""

    def __init__(self, responder) -> None:  # noqa: ANN001
        self.requests: list[httpx.Request] = []
        self._responder = responder
        self.transport = httpx.MockTransport(self._handle)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self._responder(request)


def _answering(payload: dict, status: int = 200) -> Server:
    return Server(lambda request: httpx.Response(status, json=payload))


def _ids(state: cloud_catalog.CatalogState) -> list[str]:
    return [m.id for m in state.models]


def _read(provider_id: str, server: Server, key=KEY, **kw) -> cloud_catalog.CatalogState:  # noqa: ANN001
    return read_catalog(
        _provider(provider_id), key, now=kw.pop("now", NOW), transport=server.transport, **kw
    )


# ---------- readers ----------


def test_openai_format_mistral_capabilities_and_kind_filter():
    server = _answering(_json("mistral.json"))

    state = _read("mistral", server)

    assert _ids(state) == ["codestral-mamba", "mistral-small-2506", "mistral-small-latest"]
    small = next(m for m in state.models if m.id == "mistral-small-latest")
    assert small == CatalogModel(
        id="mistral-small-latest",
        label="mistral-small-latest",
        context=131072,
        tools=True,
        reasoning=None,
        input_usd_per_mtok=None,
        output_usd_per_mtok=None,
        kind="text",
        upstream=None,
    )
    assert next(m for m in state.models if m.id == "codestral-mamba").tools is False
    # the embedding (completion_chat false), the moderation (by its name) and the item with no id
    assert state.other_count == 2
    assert (state.error_text, state.stale, state.fetched_at) == (None, False, NOW)
    [request] = server.requests
    assert str(request.url) == "https://api.mistral.ai/v1/models"
    assert request.headers["Authorization"] == f"Bearer {KEY.get_secret_value()}"


def test_openai_format_groq_context_window_and_non_text_models_left_out():
    state = _read("groq", _answering(_json("groq.json")))

    assert _ids(state) == ["llama-3.3-70b-versatile", "openai/gpt-oss-120b"]
    assert [m.context for m in state.models] == [131072, 131072]
    assert [m.tools for m in state.models] == [None, None]
    assert state.other_count == 2  # whisper, tts


def test_anthropic_format_headers_and_pagination():
    pages = {None: _json("anthropic_page1.json"), "claude-haiku-4-5": _json("anthropic_page2.json")}
    server = Server(lambda r: httpx.Response(200, json=pages[r.url.params.get("after_id")]))

    state = _read("anthropic", server)

    assert _ids(state) == ["claude-haiku-4-5", "claude-opus-4-1", "claude-sonnet-5-5"]
    assert next(m for m in state.models if m.id == "claude-sonnet-5-5").label == "Claude Sonnet 5.5"
    assert len(server.requests) == 2
    first, second = server.requests
    assert first.url.path == "/v1/models" and first.url.params["limit"] == "1000"
    assert "after_id" not in first.url.params
    assert second.url.params["after_id"] == "claude-haiku-4-5"
    for request in server.requests:
        assert request.headers["x-api-key"] == KEY.get_secret_value()
        assert request.headers["anthropic-version"] == "2023-06-01"
        assert "authorization" not in request.headers


def test_anthropic_pagination_is_bounded():
    endless = {"data": [{"id": "claude-x", "display_name": "X"}], "has_more": True, "last_id": "x"}
    server = _answering(endless)

    state = _read("anthropic", server)

    assert len(server.requests) == cloud_catalog.MAX_PAGES
    assert _ids(state) == ["claude-x"]


def test_gemini_format_strips_the_models_prefix_and_filters_kinds():
    server = _answering(_json("gemini.json"))

    state = _read("google", server)

    assert _ids(state) == ["gemini-2.5-flash", "gemma-3-27b-it"]
    assert state.other_count == 2  # embedding, imagen
    assert str(server.requests[0].url) == (
        "https://generativelanguage.googleapis.com/v1beta/openai/models"
    )


def test_openrouter_format_prices_per_million_tools_reasoning_text_only():
    state = _read("openrouter", _answering(_json("openrouter.json")), key=None)

    assert _ids(state) == [
        "anthropic/claude-sonnet-5.5",
        "meta-llama/llama-3.3-70b-instruct:free",
        "openrouter/auto",
    ]
    sonnet, free, auto = state.models
    assert sonnet == CatalogModel(
        id="anthropic/claude-sonnet-5.5",
        label="Anthropic: Claude Sonnet 5.5",
        context=200000,
        tools=True,
        reasoning=True,
        input_usd_per_mtok=2.0,
        output_usd_per_mtok=10.0,
        kind="text",
        upstream="anthropic",
    )
    assert (free.input_usd_per_mtok, free.output_usd_per_mtok) == (0.0, 0.0)
    assert (free.tools, free.reasoning, free.upstream) == (False, False, "meta-llama")
    # « -1 » is OpenRouter's variable price: unknown, not a negative price
    assert (auto.input_usd_per_mtok, auto.output_usd_per_mtok) == (None, None)
    assert state.other_count == 1  # the image model


def test_openrouter_without_a_key_sends_no_authentication_header():
    server = _answering(_json("openrouter.json"))

    state = _read("openrouter", server, key=None)

    assert state.error_text is None
    [request] = server.requests
    assert set(request.headers) & {"authorization", "x-api-key"} == set()
    assert str(request.url) == "https://openrouter.ai/api/v1/models"


def test_user_agent_of_the_harness_is_sent():
    server = _answering(_json("groq.json"))

    _read("groq", server)

    assert server.requests[0].headers["user-agent"].startswith("HarnessLab/")


# ---------- the saved list ----------


def _cache_file(provider_id: str) -> Path:
    return config.data_dir() / "cloud_catalog" / f"{provider_id}.json"


def test_fresh_list_makes_no_call_and_force_makes_one():
    server = _answering(_json("mistral.json"))
    first = _read("mistral", server)
    assert len(server.requests) == 1

    again = _read("mistral", server, now=NOW + timedelta(hours=23, minutes=59))
    assert len(server.requests) == 1  # CA3
    assert again.models == first.models
    assert (again.fetched_at, again.stale, again.error_text) == (NOW, False, None)
    assert again.other_count == 2

    forced = _read("mistral", server, now=NOW + timedelta(hours=1), force=True)
    assert len(server.requests) == 2
    assert forced.fetched_at == NOW + timedelta(hours=1)


def test_fresh_list_is_used_even_without_a_key():
    server = _answering(_json("mistral.json"))
    _read("mistral", server)

    state = _read("mistral", server, key=None, now=NOW + timedelta(hours=2))

    assert len(server.requests) == 1
    assert (state.stale, state.error_text) == (False, None) and state.models


def test_expired_list_is_read_again():
    server = _answering(_json("mistral.json"))
    _read("mistral", server)

    state = _read("mistral", server, now=NOW + timedelta(hours=24))

    assert len(server.requests) == 2
    assert state.fetched_at == NOW + timedelta(hours=24)


def test_ttl_comes_from_the_configuration():
    config.settings_path().parent.mkdir(parents=True, exist_ok=True)
    config.settings_path().write_text(json.dumps({"cloud": {"catalog_ttl_hours": 1}}))
    server = _answering(_json("mistral.json"))
    _read("mistral", server)

    _read("mistral", server, now=NOW + timedelta(minutes=59))
    assert len(server.requests) == 1
    _read("mistral", server, now=NOW + timedelta(minutes=61))
    assert len(server.requests) == 2


def test_unreadable_saved_list_is_ignored():
    path = _cache_file("mistral")
    path.parent.mkdir(parents=True)
    path.write_text("{not json", encoding="utf-8")
    server = _answering(_json("mistral.json"))

    state = _read("mistral", server)

    assert len(server.requests) == 1 and state.error_text is None
    assert json.loads(path.read_text(encoding="utf-8"))["fetched_at"] == NOW.isoformat()


@pytest.mark.parametrize(
    "content",
    [
        {"fetched_at": "hier", "models": []},
        {"fetched_at": NOW.isoformat(), "models": [{"id": "x"}]},
        {"fetched_at": NOW.isoformat()},
        [],
    ],
)
def test_saved_list_of_a_wrong_shape_is_ignored(content):
    path = _cache_file("groq")
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(content), encoding="utf-8")
    server = _answering(_json("groq.json"))

    state = _read("groq", server, now=NOW)

    assert len(server.requests) == 1 and len(state.models) == 2


def test_saved_list_holds_the_models_and_nothing_else():
    _read("openrouter", _answering(_json("openrouter.json")), key=None)

    saved = json.loads(_cache_file("openrouter").read_text(encoding="utf-8"))

    assert set(saved) == {"fetched_at", "other_count", "models"}
    assert saved["fetched_at"] == NOW.isoformat() and saved["other_count"] == 1
    assert [m["id"] for m in saved["models"]][0] == "anthropic/claude-sonnet-5.5"
    assert not list(_cache_file("openrouter").parent.glob("*.tmp"))


# ---------- failures ----------


def _with_previous_list(provider_id: str, payload: str) -> cloud_catalog.CatalogState:
    return _read(provider_id, _answering(_json(payload)))


@pytest.mark.parametrize(
    ("status", "text"),
    [
        (401, "Clé refusée par Mistral AI (HTTP 401) : la liste des modèles n'a pas été lue."),
        (403, "Clé refusée par Mistral AI (HTTP 403) : la liste des modèles n'a pas été lue."),
        (429, "Mistral AI limite les appels (HTTP 429) : liste précédente gardée."),
        (500, "Mistral AI a répondu HTTP 500 : liste précédente gardée."),
    ],
)
def test_http_failures_keep_the_previous_list(status, text):
    previous = _with_previous_list("mistral", "mistral.json")
    leaking = f"invalid key {KEY.get_secret_value()} at https://api.mistral.ai/v1/models?x=1"
    server = _answering({"message": leaking}, status)

    state = _read("mistral", server, now=NOW + timedelta(days=2))

    assert len(server.requests) == 1
    assert state.error_text == text and str(state.error) == text
    assert (state.stale, state.models, state.fetched_at) == (True, previous.models, NOW)
    assert state.other_count == previous.other_count


def test_network_error_keeps_the_previous_list_without_url_or_detail():
    previous = _with_previous_list("groq", "groq.json")

    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(f"cannot reach {request.url} with {KEY.get_secret_value()}")

    state = _read("groq", Server(refuse), now=NOW + timedelta(days=2))

    assert state.error_text == "Groq injoignable (ConnectError) : liste précédente gardée."
    assert (state.stale, state.models, state.fetched_at) == (True, previous.models, NOW)


def test_unreadable_answer_keeps_the_previous_list():
    previous = _with_previous_list("groq", "groq.json")
    for bad in (httpx.Response(200, text="<html>"), httpx.Response(200, json={"data": "x"})):
        state = _read("groq", Server(lambda r, bad=bad: bad), now=NOW + timedelta(days=2))

        assert state.error_text == "La réponse de Groq est illisible : liste précédente gardée."
        assert (state.stale, state.models) == (True, previous.models)


def test_failure_without_a_previous_list_gives_an_empty_stale_state():
    state = _read("groq", _answering({}, 429))

    assert (state.models, state.fetched_at, state.stale) == ((), None, True)
    assert state.error_text is not None and not _cache_file("groq").exists()


def test_a_failed_read_does_not_touch_the_saved_list():
    _with_previous_list("groq", "groq.json")
    before = _cache_file("groq").read_text(encoding="utf-8")

    _read("groq", _answering({}, 500), force=True)

    assert _cache_file("groq").read_text(encoding="utf-8") == before


def test_missing_key_makes_no_call_and_says_why():
    server = _answering(_json("mistral.json"))

    state = _read("mistral", server, key=None)

    assert server.requests == []  # F6
    assert state.error_text == (
        "Clé absente : la liste des modèles de Mistral AI ne se lit qu'avec une clé."
    )
    assert (state.models, state.stale, state.fetched_at) == ((), True, None)


def test_missing_key_with_an_expired_list_gives_the_previous_list():
    previous = _with_previous_list("mistral", "mistral.json")
    server = _answering(_json("mistral.json"))

    state = _read("mistral", server, key=None, now=NOW + timedelta(days=3), force=True)

    assert server.requests == []
    assert (state.stale, state.models) == (True, previous.models)
    assert state.error_text is not None and "Clé absente" in state.error_text


def test_host_outside_the_allowed_hosts_is_refused_before_any_call():
    server = _answering(_json("mistral.json"))
    stray = _provider("mistral").model_copy(update={"base_url": "https://evil.example/v1"})

    state = read_catalog(stray, KEY, now=NOW, transport=server.transport)

    assert server.requests == []
    assert state.error_text is not None and "evil.example" in state.error_text
    assert (state.models, state.stale) == ((), True)


def test_disabled_provider_host_is_not_allowed():
    groq = _provider("groq")
    config.settings_path().parent.mkdir(parents=True, exist_ok=True)
    config.settings_path().write_text(
        json.dumps({"cloud": {"providers": [{"id": "groq", "enabled": False}]}})
    )
    assert "api.groq.com" not in config.load_config().allowed_hosts
    server = _answering(_json("groq.json"))

    state = read_catalog(groq, KEY, now=NOW, transport=server.transport)

    assert server.requests == [] and state.stale


# ---------- the key never leaves (CA8) ----------


def test_key_is_in_neither_the_saved_list_nor_the_error_nor_the_journal():
    mark = get_journal().last_seq()
    _read("mistral", _answering(_json("mistral.json")))
    refresh_catalog(
        _provider("mistral"),
        KEY,
        force=True,
        now=NOW,
        transport=_answering({"message": KEY.get_secret_value()}, 401).transport,
    )

    secret = KEY.get_secret_value()
    assert secret not in _cache_file("mistral").read_text(encoding="utf-8")
    events = get_journal().events_since(mark)
    kinds = {e.kind for e in events}
    assert {"outbound_request", "cloud_catalog_updated"} <= kinds
    for event in events:
        dump = json.dumps(event.payload, default=str, ensure_ascii=False)
        assert secret not in dump


# ---------- the event ----------


def test_refresh_emits_the_event_without_the_list():
    mark = get_journal().last_seq()

    state = refresh_catalog(
        _provider("groq"), KEY, now=NOW, transport=_answering(_json("groq.json")).transport
    )

    [event] = [e for e in get_journal().events_since(mark) if e.kind == "cloud_catalog_updated"]
    assert event.payload == {
        "provider_id": "groq",
        "provider_name": _provider("groq").provider,
        "fetched_at": NOW.isoformat(),
        "count": 2,
        "error_text": None,
    }
    assert len(state.models) == 2


def test_refresh_event_carries_the_reason_of_a_failure():
    mark = get_journal().last_seq()

    refresh_catalog(_provider("groq"), KEY, now=NOW, transport=_answering({}, 429).transport)

    [event] = [e for e in get_journal().events_since(mark) if e.kind == "cloud_catalog_updated"]
    assert event.payload["count"] == 0 and event.payload["fetched_at"] is None
    assert (
        event.payload["error_text"]
        == "Groq limite les appels (HTTP 429) : liste précédente gardée."
    )


def test_refresh_emits_nothing_when_the_saved_list_is_fresh():
    server = _answering(_json("groq.json"))
    refresh_catalog(_provider("groq"), KEY, now=NOW, transport=server.transport)
    mark = get_journal().last_seq()

    refresh_catalog(
        _provider("groq"), KEY, now=NOW + timedelta(hours=1), transport=server.transport
    )

    assert len(server.requests) == 1
    assert [e for e in get_journal().events_since(mark) if e.kind == "cloud_catalog_updated"] == []


def test_messages_exist_in_the_three_languages():
    from harness_lab.messages import msg

    for lang in ("fr", "en", "de"):
        for key, kw in {
            "key_missing": {"provider": "P"},
            "key_refused": {"provider": "P", "status": 401},
            "rate_limited": {"provider": "P"},
            "http_error": {"provider": "P", "status": 500},
            "unreachable": {"provider": "P", "cause": "ConnectError"},
            "unreadable": {"provider": "P"},
            "host_refused": {"host": "h"},
        }.items():
            assert msg(f"models.cloud_catalog.{key}", lang, **kw)


# ---------- review C2, pass 1 ----------


def test_withdrawn_models_are_left_out():
    """Groq `active: false`, Mistral `archived` or a past `deprecation`: no longer callable."""
    payload = {
        "data": [
            {"id": "llama-old", "active": False},
            {"id": "mistral-archived", "archived": True},
            {"id": "mistral-gone", "deprecation": "2025-03-30T00:00:00Z"},
            {"id": "mistral-soon", "deprecation": "2099-01-01T00:00:00Z"},
            {"id": "mistral-odd", "deprecation": "bientôt"},
            {"id": "llama-new", "active": True, "archived": False, "deprecation": None},
        ]
    }

    state = _read("mistral", _answering(payload))

    assert _ids(state) == ["llama-new", "mistral-odd", "mistral-soon"]
    assert state.other_count == 3


def test_openai_models_no_text_call_can_use_are_left_out():
    usable = ["gpt-5.5", "o3-pro", "codex-mini-latest", "chatgpt-4o-latest", "gpt-4.1-mini"]
    unusable = [
        "babbage-002",
        "davinci-002",
        "gpt-3.5-turbo-instruct",
        "computer-use-preview",
        "o3-deep-research",
        "gpt-4o-mini-search-preview",
        "gpt-5-search-api",
        "gpt-4o-audio-preview",
        "gpt-realtime",
        "gpt-4o-mini-tts",
        "omni-moderation-latest",
        "gpt-image-1",
    ]
    payload = {"data": [{"id": i, "object": "model"} for i in usable + unusable]}

    state = _read("openai", _answering(payload))

    assert sorted(_ids(state)) == sorted(usable)
    assert state.other_count == len(unusable)


def test_instruct_chat_models_of_other_providers_stay_text():
    payload = {"data": [{"id": "meta-llama/llama-4-scout-17b-16e-instruct", "active": True}]}

    assert _ids(_read("groq", _answering(payload))) == ["meta-llama/llama-4-scout-17b-16e-instruct"]


@pytest.mark.parametrize("error", [httpx.InvalidURL("bad"), RuntimeError("boom"), KeyError("x")])
def test_any_failure_of_the_reading_gives_a_state_never_an_exception(error):
    previous = _with_previous_list("groq", "groq.json")

    def fail(request: httpx.Request) -> httpx.Response:
        raise error

    state = _read("groq", Server(fail), now=NOW + timedelta(days=2))

    assert state.stale and state.models == previous.models
    assert (
        state.error_text == f"Groq injoignable ({type(error).__name__}) : liste précédente gardée."
    )


@pytest.mark.parametrize(
    "entry",
    [
        {"kind": "other"},
        {"context": "128k"},
        {"tools": "yes"},
        {"input_usd_per_mtok": "1.0"},
        {"label": None},
    ],
)
def test_saved_model_of_a_wrong_type_is_ignored(entry):
    model = {
        "id": "x",
        "label": "x",
        "context": None,
        "tools": None,
        "reasoning": None,
        "input_usd_per_mtok": None,
        "output_usd_per_mtok": None,
        "kind": "text",
        "upstream": None,
    } | entry
    path = _cache_file("groq")
    path.parent.mkdir(parents=True)
    content = {"fetched_at": NOW.isoformat(), "other_count": 0, "models": [model]}
    path.write_text(json.dumps(content), encoding="utf-8")
    server = _answering(_json("groq.json"))

    state = _read("groq", server)

    assert len(server.requests) == 1 and "x" not in _ids(state)


def test_two_writings_use_their_own_temporary_file(monkeypatch):
    seen: list[str] = []
    replace = cloud_catalog.os.replace

    def spy(src, dst):  # noqa: ANN001
        seen.append(Path(src).name)
        replace(src, dst)

    monkeypatch.setattr(cloud_catalog.os, "replace", spy)
    _read("groq", _answering(_json("groq.json")))
    _read("groq", _answering(_json("groq.json")), force=True)

    assert len(seen) == 2 and seen[0] != seen[1]
    assert not list(_cache_file("groq").parent.glob("*.tmp"))


# ---------- T10: models of Google's list that are not text generators ----------

_NOT_TEXT = [
    "lyria-3-clip-preview",
    "lyria-3-pro-preview",
    "lyria-3.5",
    "lyria-4",
    "lyria-realtime-exp",
    "genie-4",
    "gemini-nano-banana-3",
    "gemini-nano-banana-2.1",
    "nano-banana-pro-preview",
    "gemini-omni-1.2-flash",
    "gemini-decision-1",
    "gemini-decision-2",
    "gemini-robotics-er-2-preview",
    "antigravity-preview-09-2026",
]
_TEXT = [
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-4-carbon",
    "gemini-helium",
    "gemini-flash-latest",
    "gemma-4-31b-it",
    "gemma-4-26b-a4b-it",
]


def _gemini_payload(names: list[str]) -> dict:
    return {"object": "list", "data": [{"id": f"models/{name}"} for name in names]}


def test_gemini_music_image_world_video_decision_and_robotics_models_are_left_out():
    state = _read("google", _answering(_gemini_payload(_NOT_TEXT + _TEXT)))

    assert _ids(state) == sorted(_TEXT)
    assert state.other_count == 14


@pytest.mark.parametrize(
    "model_id",
    [
        "openai/gpt-oss-120b",
        "mistral-small-latest",
        "qwen/qwen3.6-35b-a3b",
        "meta-llama/llama-3.3-70b-instruct",
        "gpt-6-luna",
        "omni-7b",
        "codestral-lyrical",
        "eugenie-4b",
        "banana-7b",
        "decision-7b",
        "my-robotics-llm",
        "gemini-4-omnibus",
    ],
)
def test_the_names_of_other_providers_stay_text(model_id):
    assert cloud_catalog.excluded_by_name(model_id) is False


def _old_cache(provider_id: str, names: list[str], other: int) -> None:
    """A list as 2.9.0 saved it: every name a text model."""
    path = _cache_file(provider_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    models = [
        {
            "id": name,
            "label": name,
            "context": None,
            "tools": None,
            "reasoning": None,
            "input_usd_per_mtok": None,
            "output_usd_per_mtok": None,
            "kind": "text",
            "upstream": None,
        }
        for name in names
    ]
    body = {"fetched_at": NOW.isoformat(), "other_count": other, "models": models}
    path.write_text(json.dumps(body), encoding="utf-8")


def test_a_list_saved_before_is_sorted_again_when_read():
    _old_cache("google", ["gemini-3.5-flash-lite", "genie-4", "lyria-4"], other=5)
    server = _answering({}, 500)

    fresh = _read("google", server)

    assert server.requests == []  # still the saved list
    assert _ids(fresh) == ["gemini-3.5-flash-lite"]
    assert fresh.other_count == 7
    saved = cloud_catalog.cached_catalog(_provider("google"))
    assert (_ids(saved), saved.other_count) == (["gemini-3.5-flash-lite"], 7)
    assert cloud_catalog.cached_summary("google") == (NOW, 1)


def test_a_saved_openrouter_list_is_not_sorted_by_name():
    _old_cache("openrouter", ["google/lyria-4"], other=0)

    assert _ids(cloud_catalog.cached_catalog(_provider("openrouter"))) == ["google/lyria-4"]


def test_a_model_left_out_is_refused_as_not_a_text_model():
    _old_cache("google", ["genie-4", "gemini-3.5-flash-lite"], other=0)
    cfg = config.load_config()

    with pytest.raises(config.CloudChoiceRefused) as refused:
        cfg.cloud_model_for("google", "genie-4")

    assert str(refused.value.message) == (
        "« genie-4 » de Google AI Studio n'est pas proposé comme modèle de texte : son nom désigne "
        "un autre type de modèle."
    )
    assert cfg.cloud_model(config.catalog_model_id("google", "genie-4")) is None
