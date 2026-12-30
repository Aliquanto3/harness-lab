"""Cloud providers' model lists (story C2, F5, F6, AD-15, AD-20).

`read_catalog(provider, key)` gives a provider's models of kind text, read on its own API
(`base_url + catalog_path`, never another host) in the format its `catalog` names, and kept in
`data_dir()/cloud_catalog/<provider_id>.json` (`{fetched_at, other_count, models}`: no header,
no key) for `[cloud] catalog_ttl_hours`. It never raises: a failure gives a `CatalogState`
holding the previous list (`stale = True`) and why (`error_text`, masked; `error`, the same
text as a `Message` to render in the session's language). No interface here (C5), no
`cloud_model_for` (C3): `refresh_catalog` adds the `cloud_catalog_updated` event.

Contract for C3 and C5:
    CatalogModel(id, label, context, tools, reasoning, input_usd_per_mtok, output_usd_per_mtok,
                 kind, upstream)   # None = the API does not say
    CatalogState(provider_id, fetched_at, models, error_text, stale, other_count, error)
    read_catalog(provider, key, *, force=False, now=None, transport=None) -> CatalogState
    cached_catalog(provider) -> CatalogState | None   # C3: the saved list only, no call
    cached_summary(provider_id) -> (fetched_at, count) | None   # C5a: memo by mtime
    refresh_catalog(provider, key, *, force=False, now=None, transport=None) -> CatalogState
`models` holds the kind text only (decision 3); `other_count` counts what was left out.
`transport` is for tests only (`httpx.MockTransport`).
"""

from __future__ import annotations

import json
import os
import re
import threading
import uuid
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal

import httpx
from pydantic import SecretStr

from harness_lab.config import CloudProvider, data_dir, load_config
from harness_lab.messages import Message
from harness_lab.models.cloud_base import mask_key
from harness_lab.net.factory import create_client
from harness_lab.net.guard import NetworkBlocked
from harness_lab.trace.journal import get_journal

Kind = Literal["text", "other"]
# Anthropic's list is paged: a bound, whatever `has_more` says.
MAX_PAGES = 10
PAGE_SIZE = 1000
ANTHROPIC_VERSION = "2023-06-01"
# Models that are not text generators, by their name (the API says it only for some). OpenAI's
# list also holds models no text call can use: completions only (babbage, davinci, *-instruct),
# chat completions only while its provider uses Responses (search), or a mandatory built-in tool
# (computer-use, deep-research). Responses-only models (`-pro`, `codex`) are text: kept.
# T10, Google (https://ai.google.dev/gemini-api/docs/models and the model pages, read on
# 2026-12-30; neither list gives an output modality): `lyria*` makes music, `*nano-banana*`
# images, `genie-*` worlds, `gemini-omni-*` video; `gemini-decision-*` answers on the Decisions
# API only, with no output token; `antigravity-*` is a managed agent on the Interactions API
# only. `gemini-robotics-*` does answer in text: left out on purpose all the same, a model made
# to drive robots is of no use here (story T10).
_OTHER_NAME = re.compile(
    r"embed|whisper|moderat|image|audio|rerank|transcri|speech|realtime|dall-e|sora|imagen|veo"
    r"|(^|[-_/.])(tts|ocr|live)($|[-_/.])|^aqa$"
    r"|^(babbage|davinci)-|turbo-instruct|computer-use|deep-research|search-(preview|api)"
    r"|(^|[-_/.])(lyria|nano-banana)($|[-_/.])"
    r"|^(genie|antigravity)-|^gemini-(omni|decision|robotics)-",
    re.IGNORECASE,
)
# The list formats whose kind is read from the name; OpenRouter says it, Anthropic lists text.
_NAMED_CATALOGS = ("openai", "gemini")


@dataclass(frozen=True)
class CatalogModel:
    id: str
    label: str
    context: int | None
    tools: bool | None
    reasoning: bool | None
    input_usd_per_mtok: float | None
    output_usd_per_mtok: float | None
    kind: Kind
    upstream: str | None


@dataclass(frozen=True)
class CatalogState:
    provider_id: str
    fetched_at: datetime | None  # when the list in `models` was read; None: there is none
    models: tuple[CatalogModel, ...]  # kind text only
    error_text: str | None  # why the list is not up to date (masked, French); None: it is
    stale: bool  # `models` is a former list (or none) because the reading did not happen
    other_count: int = 0  # models of another kind, left out
    error: Message | None = None  # `error_text` to render in a language


# ---------- readers, one per format ----------


def _int(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else None


def excluded_by_name(model_id: str) -> bool:
    """The name says it is not a text model a chat call can use."""
    return _OTHER_NAME.search(model_id) is not None


def _kind(model_id: str, *, chat: bool = True) -> Kind:
    return "text" if chat and not excluded_by_name(model_id) else "other"


def _withdrawn(item: dict[str, Any]) -> bool:
    """Groq's `active: false`, Mistral's `archived: true` or a `deprecation` date already past:
    listed, but no longer callable."""
    if item.get("active") is False or item.get("archived") is True:
        return True
    date = item.get("deprecation")
    if not isinstance(date, str) or not date:
        return False
    try:
        when = datetime.fromisoformat(date)
    except ValueError:
        return False
    return (when if when.tzinfo else when.replace(tzinfo=UTC)) <= datetime.now(UTC)


def _items(payload: object, key: str = "data") -> list[dict[str, Any]]:
    """The objects of `payload[key]`; raises `ValueError` when it is not a list of objects."""
    items = payload.get(key) if isinstance(payload, dict) else None
    if not isinstance(items, list):
        raise ValueError(f"no `{key}` list")
    return [item for item in items if isinstance(item, dict)]


def read_openai(payload: object) -> list[CatalogModel]:
    """OpenAI, Mistral, Groq: `data[].id`; Mistral adds `max_context_length` and
    `capabilities` (`function_calling`, `completion_chat`), Groq `context_window`."""
    models: dict[str, CatalogModel] = {}
    for item in _items(payload):
        model_id = item.get("id")
        if not isinstance(model_id, str) or not model_id or model_id in models:
            continue
        caps = item.get("capabilities") if isinstance(item.get("capabilities"), dict) else {}
        tools = caps.get("function_calling")
        models[model_id] = CatalogModel(
            id=model_id,
            label=model_id,
            context=_int(item.get("max_context_length")) or _int(item.get("context_window")),
            tools=tools if isinstance(tools, bool) else None,
            reasoning=None,
            input_usd_per_mtok=None,
            output_usd_per_mtok=None,
            kind=_kind(
                model_id, chat=caps.get("completion_chat") is not False and not _withdrawn(item)
            ),
            upstream=None,
        )
    return list(models.values())


def read_anthropic_page(payload: object) -> tuple[list[CatalogModel], str | None]:
    """One page of `GET /v1/models`: its models and the `after_id` of the next page (None on
    the last one)."""
    models = []
    for item in _items(payload):
        model_id = item.get("id")
        if not isinstance(model_id, str) or not model_id:
            continue
        name = item.get("display_name")
        models.append(
            CatalogModel(
                id=model_id,
                label=name if isinstance(name, str) and name else model_id,
                context=_int(item.get("max_input_tokens")),
                tools=None,
                reasoning=None,
                input_usd_per_mtok=None,
                output_usd_per_mtok=None,
                kind="text",
                upstream=None,
            )
        )
    after = None
    if isinstance(payload, dict) and payload.get("has_more") is True:
        last = payload.get("last_id")
        after = last if isinstance(last, str) and last else (models[-1].id if models else None)
    return models, after


def read_gemini(payload: object) -> list[CatalogModel]:
    """Google's OpenAI-compatible list: `data[].id`, written `models/<name>`."""
    models: dict[str, CatalogModel] = {}
    for item in _items(payload):
        raw = item.get("id")
        if not isinstance(raw, str):
            continue
        model_id = raw.removeprefix("models/")
        if model_id and model_id not in models:
            models[model_id] = CatalogModel(
                id=model_id,
                label=model_id,
                context=None,
                tools=None,
                reasoning=None,
                input_usd_per_mtok=None,
                output_usd_per_mtok=None,
                kind=_kind(model_id),
                upstream=None,
            )
    return list(models.values())


def _usd_per_mtok(price: object) -> float | None:
    """OpenRouter's price: dollars per token, as a string; per million tokens here. A negative
    price (« variable ») or an unreadable one is unknown."""
    try:
        per_token = float(price)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    if per_token < 0 or per_token != per_token or per_token == float("inf"):
        return None
    return round(per_token * 1_000_000, 6)


def read_openrouter(payload: object) -> list[CatalogModel]:
    models: dict[str, CatalogModel] = {}
    for item in _items(payload):
        model_id = item.get("id")
        if not isinstance(model_id, str) or not model_id or model_id in models:
            continue
        pricing = item.get("pricing") if isinstance(item.get("pricing"), dict) else {}
        params = item.get("supported_parameters")
        arch = item.get("architecture") if isinstance(item.get("architecture"), dict) else {}
        outputs = arch.get("output_modalities")
        text_only = not isinstance(outputs, list) or outputs == ["text"]
        name = item.get("name")
        models[model_id] = CatalogModel(
            id=model_id,
            label=name if isinstance(name, str) and name else model_id,
            context=_int(item.get("context_length")),
            tools="tools" in params if isinstance(params, list) else None,
            reasoning="reasoning" in params if isinstance(params, list) else None,
            input_usd_per_mtok=_usd_per_mtok(pricing.get("prompt")),
            output_usd_per_mtok=_usd_per_mtok(pricing.get("completion")),
            kind="text" if text_only else "other",
            upstream=model_id.split("/")[0] if "/" in model_id else None,
        )
    return list(models.values())


# ---------- the cache ----------


def _cache_path(provider_id: str) -> Path:
    return data_dir() / "cloud_catalog" / f"{provider_id}.json"


def _valid(model: CatalogModel) -> bool:
    """A saved model of the shape `read_catalog` writes (kind text only, decision 3)."""

    def opt(value: object, *types: type) -> bool:
        return value is None or (isinstance(value, types) and not isinstance(value, bool))

    return (
        isinstance(model.id, str)
        and bool(model.id)
        and isinstance(model.label, str)
        and model.kind == "text"
        and opt(model.context, int)
        and (model.tools is None or isinstance(model.tools, bool))
        and (model.reasoning is None or isinstance(model.reasoning, bool))
        and opt(model.input_usd_per_mtok, int, float)
        and opt(model.output_usd_per_mtok, int, float)
        and (model.upstream is None or isinstance(model.upstream, str))
    )


def _load_cache(
    provider_id: str, catalog: str | None
) -> tuple[datetime, tuple[CatalogModel, ...], int] | None:
    """The saved list, or `None` when there is none or the file is not readable (ignored).
    `catalog`, the provider's list format: a list saved before a name was left out is sorted
    again (T10), the models removed counted with the others."""
    try:
        raw = json.loads(_cache_path(provider_id).read_text(encoding="utf-8"))
        fetched_at = datetime.fromisoformat(raw["fetched_at"])
        if fetched_at.tzinfo is None:
            fetched_at = fetched_at.replace(tzinfo=UTC)
        models = tuple(CatalogModel(**entry) for entry in raw["models"])
        other = raw.get("other_count", 0)
        if not all(_valid(m) for m in models) or not isinstance(other, int) or other < 0:
            return None
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError):
        return None
    if catalog in _NAMED_CATALOGS:
        kept = tuple(m for m in models if not excluded_by_name(m.id))
        models, other = kept, other + len(models) - len(kept)
    return fetched_at, models, other


def _save_cache(
    provider_id: str, fetched_at: datetime, models: tuple[CatalogModel, ...], other: int
) -> None:
    """Atomic. Only what the API listed: no header, no key (AD-20). A failure to write is not
    an error of the reading."""
    path = _cache_path(provider_id)
    # A name of its own: two readings at once (opening and « Actualiser ») never share it.
    tmp = path.with_name(f"{path.stem}.{os.getpid()}.{uuid.uuid4().hex}.tmp")
    body = {
        "fetched_at": fetched_at.isoformat(),
        "other_count": other,
        "models": [asdict(model) for model in models],
    }
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps(body, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        tmp.unlink(missing_ok=True)


# ---------- the reading ----------


class _Failure(Exception):
    """A reading that did not happen: carries the message (without key, URL or body)."""

    def __init__(self, message: Message) -> None:
        super().__init__(str(message))
        self.message = message


def _headers(provider: CloudProvider, key: SecretStr | None) -> dict[str, str]:
    headers = {"Accept": "application/json"}
    if key is not None and provider.key_required_for_catalog:
        # A public list (OpenRouter's) is read without the key: it needs none.
        scheme = provider.auth_header.scheme
        secret = key.get_secret_value()
        headers[provider.auth_header.name] = f"{scheme} {secret}" if scheme else secret
    headers.update(provider.extra_headers)
    if provider.catalog == "anthropic" and "anthropic-version" not in {
        name.lower() for name in headers
    }:
        headers["anthropic-version"] = ANTHROPIC_VERSION
    return headers


def _get_json(
    client: httpx.Client, provider: CloudProvider, headers: dict[str, str], params: dict[str, str]
) -> object:
    url = f"{provider.base_url}{provider.catalog_path}"
    name = provider.provider
    try:
        response = client.get(url, headers=headers, params=params or None)
    except NetworkBlocked as exc:
        raise _Failure(Message("models.cloud_catalog.host_refused", host=provider.host)) from exc
    except (httpx.HTTPError, httpx.InvalidURL) as exc:
        cause = type(exc).__name__  # never `str(exc)`: it may carry the URL
        raise _Failure(
            Message("models.cloud_catalog.unreachable", provider=name, cause=cause)
        ) from exc
    status = response.status_code
    if status in (401, 403):
        raise _Failure(Message("models.cloud_catalog.key_refused", provider=name, status=status))
    if status == 429:
        raise _Failure(Message("models.cloud_catalog.rate_limited", provider=name))
    if status != 200:
        raise _Failure(Message("models.cloud_catalog.http_error", provider=name, status=status))
    try:
        return response.json()
    except ValueError as exc:
        raise _Failure(Message("models.cloud_catalog.unreadable", provider=name)) from exc


def _fetch(
    client: httpx.Client, provider: CloudProvider, key: SecretStr | None
) -> list[CatalogModel]:
    headers = _headers(provider, key)
    unreadable = _Failure(Message("models.cloud_catalog.unreadable", provider=provider.provider))
    try:
        if provider.catalog == "anthropic":
            models: list[CatalogModel] = []
            after: str | None = None
            for _ in range(MAX_PAGES):
                params = {"limit": str(PAGE_SIZE)} | ({"after_id": after} if after else {})
                page, after = read_anthropic_page(_get_json(client, provider, headers, params))
                models += page
                if after is None:
                    break
            return list({m.id: m for m in models}.values())
        payload = _get_json(client, provider, headers, {})
        readers = {"openai": read_openai, "gemini": read_gemini, "openrouter": read_openrouter}
        return readers[provider.catalog](payload)
    except (ValueError, RecursionError) as exc:  # `_items`: not a list of models
        raise unreadable from exc


def _state_from_cache(
    provider: CloudProvider,
    cached: tuple[datetime, tuple[CatalogModel, ...], int] | None,
    failure: Message,
    key: SecretStr | None,
) -> CatalogState:
    text = mask_key(str(failure), key)
    fetched_at, models, other = cached if cached else (None, (), 0)
    return CatalogState(provider.id, fetched_at, models, text, True, other, failure)


def cached_catalog(provider: CloudProvider) -> CatalogState | None:
    """C3 (T4, CA4): the provider's last list read, as saved, however old: never a network
    call. `None` when none was ever read (or its file is unreadable)."""
    cached = _load_cache(provider.id, provider.catalog)
    if cached is None:
        return None
    return CatalogState(provider.id, cached[0], cached[1], None, False, cached[2])


# C5a: `cached_summary`'s memo, by cache file: `(mtime_ns, size, fetched_at, count)`.
_SUMMARIES: dict[str, tuple[int, int, datetime, int]] = {}
_SUMMARIES_LOCK = threading.Lock()


def cached_summary(provider_id: str) -> tuple[datetime, int] | None:
    """C5a (`/api/diagnostic`, never a network call): when the saved list was read and how
    many models of kind text it holds. Parsed again only when the file's mtime or size
    changed (OpenRouter's list is about 1 MB); `None` without a readable list."""
    path = _cache_path(provider_id)
    try:
        stat = path.stat()
    except OSError:
        return None
    memo_key = str(path)
    with _SUMMARIES_LOCK:
        memo = _SUMMARIES.get(memo_key)
    if memo is not None and memo[:2] == (stat.st_mtime_ns, stat.st_size):
        return memo[2], memo[3]
    provider = load_config().cloud_provider(provider_id)
    cached = _load_cache(provider_id, provider.catalog if provider is not None else None)
    if cached is None:
        return None
    with _SUMMARIES_LOCK:
        _SUMMARIES[memo_key] = (stat.st_mtime_ns, stat.st_size, cached[0], len(cached[1]))
    return cached[0], len(cached[1])


def read_catalog(
    provider: CloudProvider,
    key: SecretStr | None,
    *,
    force: bool = False,
    now: datetime | None = None,
    transport: httpx.BaseTransport | None = None,
) -> CatalogState:
    """A provider's models of kind text. A list saved less than `[cloud] catalog_ttl_hours`
    ago is returned without any call (CA3), unless `force` (« Actualiser »). A key the list
    needs and `key` lacks: no call (F6), the saved list with the reason. Any failure: the
    saved list kept (`stale`), with the reason; never an exception."""
    now = now or datetime.now(UTC)
    cached = _load_cache(provider.id, provider.catalog)
    cfg = load_config()
    if cached and not force:
        age = now - cached[0]
        if timedelta(0) <= age < timedelta(hours=cfg.cloud_catalog_ttl_hours):
            return CatalogState(provider.id, cached[0], cached[1], None, False, cached[2])
    if provider.key_required_for_catalog and key is None:
        failure = Message("models.cloud_catalog.key_missing", provider=provider.provider)
        return _state_from_cache(provider, cached, failure, key)
    timeout = httpx.Timeout(cfg.cloud_read_timeout_s, connect=cfg.cloud_connect_timeout_s)
    try:
        with create_client(timeout=timeout, transport=transport) as client:
            listed = _fetch(client, provider, key)
    except _Failure as failure:
        return _state_from_cache(provider, cached, failure.message, key)
    except Exception as exc:  # noqa: BLE001 - the contract: never an exception (C5's page)
        cause = type(exc).__name__  # never `str(exc)`: it may carry the URL or the key
        failure = Message(
            "models.cloud_catalog.unreachable", provider=provider.provider, cause=cause
        )
        return _state_from_cache(provider, cached, failure, key)
    models = tuple(sorted((m for m in listed if m.kind == "text"), key=lambda m: m.id.lower()))
    other = len(listed) - len(models)
    _save_cache(provider.id, now, models, other)
    return CatalogState(provider.id, now, models, None, False, other)


def refresh_catalog(
    provider: CloudProvider,
    key: SecretStr | None,
    *,
    force: bool = False,
    now: datetime | None = None,
    transport: httpx.BaseTransport | None = None,
) -> CatalogState:
    """`read_catalog`, then the `cloud_catalog_updated` event (the page's refresh): neither the
    list nor the key. Not emitted when the saved list was fresh and nothing was read."""
    cached = _load_cache(provider.id, provider.catalog)
    state = read_catalog(provider, key, force=force, now=now, transport=transport)
    unchanged = state.error_text is None and cached is not None and state.fetched_at == cached[0]
    if not unchanged:
        get_journal().emit(
            "cloud_catalog_updated",
            {
                "provider_id": provider.id,
                "provider_name": provider.provider,
                "fetched_at": state.fetched_at.isoformat() if state.fetched_at else None,
                "count": len(state.models),
                "error_text": state.error_text,
            },
        )
    return state
