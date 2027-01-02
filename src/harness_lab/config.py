"""Resolves HarnessLab's runtime paths and merges configuration (AD-20).

Only this module resolves paths. Defaults live in ``harness-lab.toml`` (repo),
overrides in ``settings.json`` (data dir), written by the session only.
"""

from __future__ import annotations

import contextlib
import dataclasses
import errno
import hashlib
import ipaddress
import json
import math
import os
import re
import sys
import threading
import time
import tomllib
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from functools import cached_property
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import TYPE_CHECKING, Annotated, Any, Literal, Self
from urllib.parse import urlsplit

# ponytail: pydantic is imported before the network guard (cli imports config first); it
# opens no connection at import, so the guard still precedes any network access.
from pydantic import (
    AliasChoices,
    BaseModel,
    ConfigDict,
    Field,
    PrivateAttr,
    SecretStr,
    ValidationError,
    ValidationInfo,
    field_validator,
    model_validator,
)

if TYPE_CHECKING:  # `messages` imports `config`
    from harness_lab.messages import Message
    from harness_lab.models.gpu import GpuInfo


def data_dir() -> Path:
    """Return the single directory holding all runtime data (AD-20).

    Windows: %LOCALAPPDATA%\\HarnessLab. Other platforms: ~/.local/share/harness-lab.
    2.0.0: `HARNESS_LAB_DATA_DIR` (former `WAVESTACK_DATA_DIR` read as a fallback); without
    it, the former default directory is copied to the new one the first time (`compat`).
    """
    from harness_lab import compat

    override = compat.getenv("HARNESS_LAB_DATA_DIR")
    if override:
        return Path(override)
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local"))
        new, legacy = base / "HarnessLab", base / compat.LEGACY_DIR_WINDOWS
    else:
        share = Path.home() / ".local" / "share"
        new, legacy = share / "harness-lab", share / compat.LEGACY_DIR_POSIX
    compat.migrate_data_dir(legacy, new)
    return new


def repo_root() -> Path:
    """Return the repository root (where harness-lab.toml lives)."""
    return Path(__file__).resolve().parents[2]


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# Languages (2/5): the text fields a settings.json may hold were named `*_fr` before; that
# name is still read, `*_text` is the one written.
_LEGACY_TEXT_KEYS = ("hosting", "notes", "note", "label")


def _text_alias(name: str) -> AliasChoices:
    return AliasChoices(f"{name}_text", f"{name}_fr")


def _legacy_text_keys(value: Any) -> Any:
    """`value` with each former `{name}_fr` key of `_LEGACY_TEXT_KEYS` named `{name}_text`,
    at any depth; a dict holding both keeps `{name}_text`."""
    if isinstance(value, list):
        return [_legacy_text_keys(item) for item in value]
    if not isinstance(value, dict):
        return value
    renamed: dict[str, Any] = {}
    for key, item in value.items():
        base = key.removesuffix("_fr") if isinstance(key, str) else key
        if base in _LEGACY_TEXT_KEYS and key != base:
            if f"{base}_text" in value:
                continue
            key = f"{base}_text"
        renamed[key] = _legacy_text_keys(item)
    return renamed


# Story 23: the only request headers `net` traces in clear, lower-cased (AD-15). A closed
# allow-list, not a deny-list: any other header's value is masked before the journal.
PUBLIC_HEADERS = frozenset(
    {
        "host",
        "accept",
        "accept-encoding",
        "accept-language",
        "cache-control",
        "connection",
        "content-length",
        "content-type",
        "mcp-protocol-version",
        "user-agent",
    }
)

# Recette du 02/10 (R2): the only response headers of an error (`outbound_response`) traced
# in clear, lower-cased, plus the quota prefixes: the proof of a refusal, nothing else.
PUBLIC_RESPONSE_HEADERS = frozenset({"content-type", "content-length", "date", "retry-after"})
# Native providers 3/5: Anthropic's quota headers (`anthropic-ratelimit-*`).
PUBLIC_RESPONSE_PREFIXES = ("x-ratelimit-", "ratelimit-", "anthropic-ratelimit-")


class AuthHeader(_Strict):
    name: str = "Authorization"
    scheme: str = "Bearer"

    @field_validator("name")
    @classmethod
    def _not_a_public_header(cls, value: str) -> str:
        """Story 23: a key sent under a header traced in clear would reach the journal."""
        if value.strip().lower() in PUBLIC_HEADERS:
            raise ValueError(
                f"L'en-tête « {value} » est tracé en clair dans le journal : "
                "la clé ne peut pas y être envoyée."
            )
        return value


class CloudReasoning(_Strict):
    """What the reasoning brick adds to the body (AD-6). `resend`: the reasoning received goes
    back to the provider in the form of `format` (AD-4). `tags`: the opening and closing tags
    `think_tags` reads in `content` (Gemini writes `<thought>`). `thinking_blocks` (native
    providers 3/5, Anthropic): the provider's own blocks, sent back verbatim, signature
    included, to the entry that produced them only. `reasoning_items` (native providers 4/5,
    OpenAI's Responses API): the `reasoning` items received, `encrypted_content` and `summary`
    included, sent back verbatim the same way."""

    format: Literal["field", "content_blocks", "think_tags", "thinking_blocks", "reasoning_items"]
    on: dict[str, Any] = {}
    off: dict[str, Any] = {}
    always: bool = False
    resend: bool = False
    tags: tuple[Annotated[str, Field(min_length=1)], Annotated[str, Field(min_length=1)]] = (
        "<think>",
        "</think>",
    )


class CloudLongPromptPricing(_Strict):
    """G3: the prices (dollars per million tokens) a request pays when its whole prompt, cached
    tokens included, is above `above_tokens`; each absent cache price stays the long input
    price (CAP-4), never the base tier's."""

    above_tokens: int = Field(ge=1)
    input_usd_per_mtok: float = Field(ge=0, allow_inf_nan=False)
    output_usd_per_mtok: float = Field(ge=0, allow_inf_nan=False)
    cache_read_usd_per_mtok: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    cache_write_usd_per_mtok: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    cache_write_1h_usd_per_mtok: float | None = Field(default=None, ge=0, allow_inf_nan=False)


class CloudPricing(_Strict):
    """FinOps: a cloud model's list prices, in US dollars per million tokens, and the day they
    were read on the provider's page (`checked`, ISO). The cost of a call is an estimate.
    Native providers 2/5 (CAP-4): the prices of the input tokens read from the provider's
    cache (`cache_read_usd_per_mtok`) and written to it (`cache_write_usd_per_mtok`), each
    optional; an absent one is the input price."""

    input_usd_per_mtok: float = Field(ge=0, allow_inf_nan=False)
    output_usd_per_mtok: float = Field(ge=0, allow_inf_nan=False)
    cache_read_usd_per_mtok: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    cache_write_usd_per_mtok: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    # V1.3 story 5: the price of a write kept for 1 h; absent, 2 × the input price (Anthropic's
    # rule, `CACHE_WRITE_1H_FACTOR` in `cloud_base`).
    cache_write_1h_usd_per_mtok: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    # G3: a higher tier for a long prompt (Claude Haiku 5.5: above 100 000 tokens, cache
    # included, per request); absent, one price for every prompt size.
    long_prompt: CloudLongPromptPricing | None = None
    checked: date


class CloudImpacts(_Strict):
    """GreenOps: the names EcoLogits knows a cloud model by (`provider`, `model`, as in its
    model repository) and the electricity mix of the estimate (`zone`, ISO 3166-1 alpha-3, or
    `WOR`); without `zone`, the provider's own in EcoLogits. `note_text`: what the estimate
    stands for, added to each call's note (a model estimated through another one)."""

    provider: str = Field(min_length=1)
    model: str = Field(min_length=1)
    zone: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    note_text: str | None = Field(default=None, validation_alias=_text_alias("note"))


def is_loopback(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


# The model loaded at startup when several files are usable and none was chosen (installers
# download it by default; `tests/test_installers.py` keeps them equal).
DEFAULT_MODEL_FILE = "Qwen3.5-2B-Q4_K_M.gguf"
OUTPUT_RESERVE = 512  # AD-9: the output reserve of a model that does not reason
MAX_RESERVE = 1536  # AD-9: the largest output reserve; `tpm // 2` must exceed it
# Story 26 (AD-9): the windows the interface offers, the one list read by the intention and
# the panel; `[context] window` defaults to `DEFAULT_WINDOW` (a value set by hand outside the
# list is still read, never offered).
WINDOW_CHOICES = (4096, 8192, 16384)
DEFAULT_WINDOW = 4096
DEFAULT_TOOL_RESULT_MAX_TOKENS = 1200  # lot B (N3): `[tools] result_max_tokens`
DEFAULT_REASONING_BUDGET = 768  # lot C (N4), lot J: `[reasoning] budget_tokens`
MIN_REASONING_BUDGET = 128  # lot C: the floor, and what is always left to the answer
# Lot D: `[net] contact`, the way to reach the demo's maintainers, sent in the User-Agent.
DEFAULT_NET_CONTACT = "https://github.com/Aliquanto3/harness-lab"
DEFAULT_EUR_PER_USD = 0.86  # FinOps: `[finops] eur_per_usd`
DEFAULT_MAX_SESSION_USD = 5.0  # FinOps (CAP-4): `[finops] max_session_usd`
# GreenOps: `[greenops] local_gco2e_per_kwh`, EcoLogits' France mix (life cycle).
DEFAULT_LOCAL_GCO2E_PER_KWH = 41.4


# Cloud providers (C1): `unknown`, what an aggregator's model gets when it declares nothing
# (the data policy depends on the host the request is routed to).
Training = Literal["yes", "no", "opt_out", "unknown"]
CloudApi = Literal["openai_chat", "anthropic_messages", "openai_responses"]


def _https_base_url(value: str) -> str:
    parts = urlsplit(value)
    host = parts.hostname or ""
    if parts.scheme != "https" and not (parts.scheme == "http" and is_loopback(host)):
        raise ValueError("base_url must be https (http for the loopback only)")
    if not host or parts.query or parts.fragment:
        raise ValueError("base_url needs a host and no query nor fragment")
    return value.rstrip("/")


def _https_page(value: str | None) -> str | None:
    """S21: the address of a page the user opens in the browser: https, a host, no account."""
    if value is not None:
        parts = urlsplit(value)
        if parts.scheme != "https" or not parts.hostname or parts.username is not None:
            raise ValueError("pricing_url must be an https address with a host")
    return value


def _extra_headers_allowed(value: dict[str, str], info: ValidationInfo) -> dict[str, str]:
    """AD-5: a fixed header traced in clear would hide nothing, and one that replaces
    `Content-Type` or the key's header would change what is sent: both are refused.
    `auth_header` is declared before: read from `info.data` (absent if it was invalid)."""
    auth = info.data.get("auth_header")
    reserved = {"content-type"} | ({auth.name.strip().lower()} if auth else set())
    for name in value:
        lowered = name.strip().lower()
        if lowered in reserved:
            raise ValueError(
                f"L'en-tête « {name} » est posé par l'adaptateur lui-même "
                "(Content-Type ou authentification) : extra_headers ne peut pas le remplacer."
            )
        if lowered in PUBLIC_HEADERS:
            raise ValueError(
                f"L'en-tête « {name} » est tracé en clair dans le journal : "
                "il ne peut pas figurer dans extra_headers."
            )
    return value


def output_reserve(reasoning: bool) -> int:
    """AD-9, the single rule of the output reserve: 1 536 while the model reasons, else 512."""
    return MAX_RESERVE if reasoning else OUTPUT_RESERVE


class CloudModel(_Strict):
    """One `[[cloud.models]]` entry (AD-20). No key field: `key_env` names an environment
    variable, never holds a value. `min_interval_s`: the least time between two sends to
    this entry (AD-16). `api` (AD-26, CAP-1): the provider API the entry speaks, which picks
    its engine and the translator of its body; `openai_chat` (Chat Completions) by default, or
    `anthropic_messages` (Anthropic's Messages API, native providers 3/5) or `openai_responses`
    (OpenAI's Responses API, native providers 4/5). `extra_headers`
    (AD-5): fixed, non-secret headers sent after the authentication header; a header traced
    in clear, `Content-Type` or the authentication header itself is refused."""

    id: str = Field(pattern=r"^[a-z0-9_]+$")
    provider: str = Field(min_length=1)
    base_url: str
    model: str = Field(min_length=1)
    api: CloudApi = "openai_chat"
    auth_header: AuthHeader = AuthHeader()
    extra_headers: dict[str, str] = {}
    # Native providers 4/5: the Responses API names its output limit `max_output_tokens`.
    max_tokens_field: Literal["max_tokens", "max_completion_tokens", "max_output_tokens"] = (
        "max_tokens"
    )
    stream_usage: bool = False
    tools: bool = False
    reasoning: CloudReasoning | None = None
    context: int = Field(gt=0)
    tpm: int | None = Field(default=None, gt=0)
    window: int | None = Field(default=None, gt=0)
    hosting_text: str = Field(min_length=1, validation_alias=_text_alias("hosting"))
    training: Training
    trial: bool = False
    notes_text: str = Field(default="", validation_alias=_text_alias("notes"))
    # E3: the provider's data policy, one fact per field (the warning's table); operator texts,
    # never translated, inherited from the provider as `notes_text` (`_with_provider`).
    training_note_text: str = ""
    retention_text: str = ""
    offer_text: str = ""
    region_text: str = ""
    key_note_text: str = ""
    before_text: str = ""
    terms_checked: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    enabled: bool = True
    key_env: str | None = Field(default=None, pattern=r"^[A-Z_][A-Z0-9_]*$")
    min_interval_s: float | None = Field(default=None, gt=0, le=60)
    # Story 29: the sampling settings the « LLM nu » screen may send; none by default (the
    # provider's own). Top-k and min-p are never sent to a provider.
    sampling: list[Literal["temperature", "top_p"]] = []
    # Ignored: it served the forced actions, removed (story 16.8); kept so that an existing
    # `harness-lab.toml` that still sets it loads (`extra="forbid"`).
    tool_call_extra: dict[str, Any] = {}
    # FinOps: the declared prices; without them, no cost is computed nor shown for this model.
    pricing: CloudPricing | None = None
    # GreenOps: the model's names in EcoLogits; without them, no footprint is estimated.
    impacts: CloudImpacts | None = None
    # Cloud providers (C1): the `[[cloud.providers]]` entry the model inherits from (fields
    # it does not declare, see `_with_provider`); `None`, a self-contained entry as before.
    provider_id: str | None = Field(default=None, pattern=r"^[a-z0-9_]+$")
    # Cloud providers (C1): set and tested by hand for the demo, listed first by the catalog.
    recommended: bool = False
    # Cloud providers (C3): built from its provider's model list (`Config.cloud_model_for`),
    # never declared: its price is unknown when the list gives none (« non compté », T5).
    from_catalog: bool = False

    @field_validator("base_url")
    @classmethod
    def _https_without_query(cls, value: str) -> str:
        return _https_base_url(value)

    @field_validator("extra_headers")
    @classmethod
    def _extra_headers_not_reserved(
        cls, value: dict[str, str], info: ValidationInfo
    ) -> dict[str, str]:
        return _extra_headers_allowed(value, info)

    @property
    def host(self) -> str:
        return urlsplit(self.base_url).hostname or ""

    @property
    def always_reasons(self) -> bool:
        return self.reasoning is not None and self.reasoning.always

    def reserve_for(self, reasoning: bool) -> int:
        """AD-9: the reasoning reserve while it reasons (brick on, or `always`), else 512."""
        return output_reserve(reasoning or self.always_reasons)

    @property
    def reserve(self) -> int:
        """The reserve with the reasoning brick off (« Tester », the window check)."""
        return self.reserve_for(False)

    def sampling_sent(self, reasoning: bool) -> list[str]:
        """Story 29: the sampling settings the « LLM nu » screen may send. Native providers
        3/5: Anthropic refuses `temperature` and `top_p` while the model thinks, so an
        `anthropic_messages` entry sends none then (brick on, or `always`); nor does an
        `openai_responses` one (native providers 4/5, the same rule)."""
        native = ("anthropic_messages", "openai_responses")
        if self.api in native and (reasoning or self.always_reasons):
            return []
        return list(self.sampling)

    def reasoning_params(self, reasoning: bool) -> dict[str, Any]:
        """AD-6: `on` while the model reasons (brick on, or `always`), else `off`. A field set
        to `null` is left out: `settings.json` merges into `harness-lab.toml` field by field, and
        `null` is how it removes a field the preset declares."""
        if self.reasoning is None:
            return {}
        on = reasoning or self.reasoning.always
        params = self.reasoning.on if on else self.reasoning.off
        return {key: value for key, value in params.items() if value is not None}


class ProviderDefaults(_Strict):
    """Cloud providers (C1): the per-call settings a provider's models inherit when they do
    not declare them (`stream_usage`, `min_interval_s`, `sampling`); unset, the model's own
    default."""

    stream_usage: bool | None = None
    min_interval_s: float | None = Field(default=None, gt=0, le=60)
    sampling: list[Literal["temperature", "top_p"]] | None = None


class CloudProvider(_Strict):
    """One `[[cloud.providers]]` entry (C1, AD-20): what every model of a provider shares (its
    host, API, key, data policy), declared once. No key field, as for `CloudModel`. `catalog`:
    the format of its model list, read at `base_url + catalog_path` (story C2), with the key
    unless `key_required_for_catalog` is false (OpenRouter's public list). `enabled = false`
    leaves out the provider, its host (AD-15) and its models. `ecologits_provider`: its name
    in EcoLogits, for the models that declare no `impacts` (story C3). `pricing_url` (S21): its
    page of prices, opened by the user's browser, never read by HarnessLab."""

    id: str = Field(pattern=r"^[a-z0-9_]+$")
    provider: str = Field(min_length=1)
    base_url: str
    api: CloudApi = "openai_chat"
    catalog: Literal["openai", "anthropic", "gemini", "openrouter"]
    catalog_path: str = "/models"
    key_env: str | None = Field(default=None, pattern=r"^[A-Z_][A-Z0-9_]*$")
    key_required_for_catalog: bool = True
    auth_header: AuthHeader = AuthHeader()
    extra_headers: dict[str, str] = {}
    hosting_text: str = Field(min_length=1, validation_alias=_text_alias("hosting"))
    training: Training
    notes_text: str = Field(default="", validation_alias=_text_alias("notes"))
    # E3: the provider's data policy, one fact per field (the warning's table); operator texts,
    # never translated, inherited from the provider as `notes_text` (`_with_provider`).
    training_note_text: str = ""
    retention_text: str = ""
    offer_text: str = ""
    region_text: str = ""
    key_note_text: str = ""
    before_text: str = ""
    terms_checked: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    defaults: ProviderDefaults = ProviderDefaults()
    ecologits_provider: str | None = Field(default=None, min_length=1)
    pricing_url: str | None = None
    enabled: bool = True

    @field_validator("pricing_url")
    @classmethod
    def _pricing_page(cls, value: str | None) -> str | None:
        return _https_page(value)

    @field_validator("base_url")
    @classmethod
    def _https_without_query(cls, value: str) -> str:
        return _https_base_url(value)

    @field_validator("extra_headers")
    @classmethod
    def _extra_headers_not_reserved(
        cls, value: dict[str, str], info: ValidationInfo
    ) -> dict[str, str]:
        return _extra_headers_allowed(value, info)

    @field_validator("catalog_path")
    @classmethod
    def _path_on_the_same_host(cls, value: str) -> str:
        """AD-15: the list is read on the provider's own host, under `base_url`: a path that
        could name another host or leave the URL's path is refused."""
        if not value.startswith("/") or any(part in value for part in ("?", "#", "\\", "//", "%")):
            raise ValueError("catalog_path must start with / and hold no ?, #, \\, // nor %")
        if any(segment in (".", "..") for segment in value.split("/")):
            raise ValueError("catalog_path may not hold a . or .. segment")
        return value

    @property
    def host(self) -> str:
        return urlsplit(self.base_url).hostname or ""

    @property
    def aggregator(self) -> bool:
        """A relay to other hosts (OpenRouter): its data policy and sampling are not its
        models'."""
        return self.catalog == "openrouter"


# C1: the fields a `[[cloud.models]]` entry inherits from its provider when it does not
# declare them, with the names a declaration may use (`_text_alias`).
_INHERITED_NAMES = {
    "hosting_text": ("hosting_text", "hosting_fr"),
    "notes_text": ("notes_text", "notes_fr"),
}

# E3: the data policy's fields, inherited one by one as `notes_text` (`training_note_text`
# only with `training`, see `_with_provider`).
POLICY_FIELDS = (
    "training_note_text",
    "retention_text",
    "offer_text",
    "region_text",
    "key_note_text",
    "before_text",
    "terms_checked",
)


def _with_provider(entry: dict[str, Any], provider: CloudProvider) -> dict[str, Any]:
    """C1: `entry` completed by its provider before validation. Inherited when not declared:
    the provider's name, `base_url`, `api`, `key_env`, `auth_header`, `hosting_text`,
    `training`, `notes_text`, the data policy's `POLICY_FIELDS` (`training_note_text` only
    with `training`, never from an aggregator) and its `defaults`; `extra_headers` merge (the
    model's win, names compared without case). Never inherited: the model's own fields
    (`model`, `context`, `reasoning`, `max_tokens_field`, `tpm`, `window`, `pricing`,
    `impacts`). An aggregator's `training` is `unknown` and its `sampling` is not passed on."""
    inherited: dict[str, Any] = {
        "provider": provider.provider,
        "base_url": provider.base_url,
        "api": provider.api,
        "auth_header": provider.auth_header.model_dump(),
        "hosting_text": provider.hosting_text,
        "training": "unknown" if provider.aggregator else provider.training,
        "notes_text": provider.notes_text,
        **{name: getattr(provider, name) for name in POLICY_FIELDS},
        **provider.defaults.model_dump(exclude_none=True),
    }
    if provider.aggregator or "training" in entry:
        # E3: the note explains the provider's `training`; never passed with another one.
        inherited.pop("training_note_text")
    if provider.key_env:
        inherited["key_env"] = provider.key_env
    if provider.aggregator:
        inherited.pop("sampling", None)
    merged = {
        name: value
        for name, value in inherited.items()
        if not any(alias in entry for alias in _INHERITED_NAMES.get(name, (name,)))
    }
    merged.update(entry)
    own = entry.get("extra_headers", {})
    if isinstance(own, dict):  # anything else is left to the validation, which refuses it
        lowered = {str(name).strip().lower() for name in own}
        shared = {
            name: value
            for name, value in provider.extra_headers.items()
            if name.strip().lower() not in lowered
        }
        merged["extra_headers"] = {**shared, **own}
    return merged


class CloudEmbeddingPricing(_Strict):
    """J9 (AD-40): a cloud embedding's list price, in US dollars per million input tokens (no
    output is billed), and the day it was read on the provider's page."""

    input_usd_per_mtok: float = Field(ge=0, allow_inf_nan=False)
    checked: date


class CloudEmbedding(_Strict):
    """One `[[cloud.embeddings]]` entry (J9, AD-40), for the RAG brick only. Its host, key and
    data policy are those of its `[[cloud.providers]]` entry, never its own: no address and no
    key field here. `pricing` is required: without it, no cap could hold. Built by `declared`."""

    id: str = Field(pattern=r"^[a-z0-9_]+$")
    provider_id: str
    model: str = Field(min_length=1)
    api: Literal["openai_embeddings"] = "openai_embeddings"
    dims: int = Field(gt=0, le=8192)  # sqlite-vec's largest vector
    max_tokens: int = Field(gt=0)
    batch_max_inputs: int = Field(gt=0, le=2048)
    query_prefix: str = ""
    passage_prefix: str = ""
    license: str | None = Field(default=None, min_length=1)
    pricing: CloudEmbeddingPricing
    enabled: bool = True
    _source: CloudProvider = PrivateAttr()

    @classmethod
    def declared(cls, entry: Any, source: CloudProvider) -> Self:
        model = cls.model_validate(entry)
        model._source = source
        return model

    @property
    def source(self) -> CloudProvider:
        return self._source

    @property
    def label_text(self) -> str:
        return f"{self.model} ({self._source.provider})"

    @property
    def declaration(self) -> str:
        """What gives its vectors their meaning, kept in the index: another provider, address,
        model or passage prefix under the same id needs a new index. `query_prefix` changes the
        question only, never what was indexed."""
        source = (self.provider_id, self.base_url, self.model, self.passage_prefix)
        return hashlib.sha256(json.dumps(source).encode("utf-8")).hexdigest()

    # What `cloud_base` reads of an entry, all of it the provider's.

    @property
    def provider(self) -> str:
        return self._source.provider

    @property
    def base_url(self) -> str:
        return self._source.base_url

    @property
    def host(self) -> str:
        return self._source.host

    @property
    def auth_header(self) -> AuthHeader:
        return self._source.auth_header

    @property
    def extra_headers(self) -> dict[str, str]:
        return self._source.extra_headers

    @property
    def min_interval_s(self) -> float | None:
        return self._source.defaults.min_interval_s


def _rejected(key: str, name: Any, exc: ValidationError) -> str:
    """Why a cloud entry was left out: the invalid fields, and the reason of a header's
    (story 23, native providers 1/5) in French (the other reasons are not)."""
    fields = ", ".join(".".join(str(p) for p in e["loc"]) or "entrée" for e in exc.errors())
    reasons = "".join(
        f" {e['msg'].removeprefix('Value error, ')}"
        for e in exc.errors()
        if e["loc"][:1] in (("auth_header",), ("extra_headers",)) and e["type"] == "value_error"
    )
    return _message(key, name=name, fields=fields, reasons=reasons)


# Cloud providers (C3, F7): the window of a catalog model whose list does not give one.
DEFAULT_CATALOG_CONTEXT = 8192
_LOSSLESS_SLUG = re.compile(r"^[a-z0-9]+(_[a-z0-9]+)*$")


def catalog_model_id(provider_id: str, model_id: str) -> str:
    """C3: the `CloudModel.id` of a provider's catalog model, `<provider_id>__<slug>`, matching
    `^[a-z0-9_]+$` and injective. A model id already of the form `a_b1` (no `__`) is its own
    slug; any other (capitals, `/`, `:`, `.`, `-`, `__`) is normalised, then given `__` and 10
    hexadecimal digits of its SHA-256: a normalised slug always holds `__`, a kept one never,
    so `a/b`, `a_b` and `A_b` never share an id."""
    if _LOSSLESS_SLUG.match(model_id):
        return f"{provider_id}__{model_id}"
    base = re.sub(r"[^a-z0-9]+", "_", model_id.lower()).strip("_") or "m"
    digest = hashlib.sha256(model_id.encode("utf-8")).hexdigest()[:10]
    return f"{provider_id}__{base}__{digest}"


class CloudChoiceRefused(ValueError):
    """C3: why a provider's model cannot be chosen (CA4), as a `Message`."""

    def __init__(self, message: Message) -> None:
        super().__init__(str(message))
        self.message = message


def catalog_cloud_model(provider: CloudProvider, row: Any, fetched_at: date | None) -> CloudModel:
    """C3 (T4, F7): the `CloudModel` of `row` (a `CatalogModel` of `provider`'s list), with
    prudent defaults: the provider's fields (`_with_provider`), the list's window (else
    `DEFAULT_CATALOG_CONTEXT`) and tool calling (else none), no driven reasoning, neither the
    provider's `sampling` nor `stream_usage`, the list's prices (OpenRouter) else none, the
    output limit's name of the provider's API, the EcoLogits names when EcoLogits knows the
    model (T6). Raises `ValidationError` when the list's description cannot make one."""
    from harness_lab.greenops import ecologits_match

    entry: dict[str, Any] = {
        "id": catalog_model_id(provider.id, row.id),
        "provider_id": provider.id,
        "model": row.id,
        "context": row.context if row.context and row.context > 0 else DEFAULT_CATALOG_CONTEXT,
        "tools": row.tools is True,
        "max_tokens_field": (
            "max_output_tokens" if provider.api == "openai_responses" else "max_tokens"
        ),
        "stream_usage": False,
        "sampling": [],
        "from_catalog": True,
    }
    prices = (row.input_usd_per_mtok, row.output_usd_per_mtok)
    if all(isinstance(v, int | float) and v >= 0 for v in prices) and fetched_at is not None:
        entry["pricing"] = {
            "input_usd_per_mtok": prices[0],
            "output_usd_per_mtok": prices[1],
            "checked": fetched_at,
        }
    impacts = ecologits_match(provider.ecologits_provider, row.id, aggregator=provider.aggregator)
    if impacts is not None:
        entry["impacts"] = impacts
    return CloudModel.model_validate(_with_provider(entry, provider))


def selected_model_value(kind: str, ref: str, entry: CloudModel | None = None) -> dict[str, str]:
    """AD-20, C3: the `selected_model` written to settings.json: `{kind, ref}`, or for a
    catalog model `{kind: cloud, provider, model}` (its id is derived, never stored)."""
    if kind == "cloud" and entry is not None and entry.from_catalog and entry.provider_id:
        return {"kind": "cloud", "provider": entry.provider_id, "model": entry.model}
    return {"kind": kind, "ref": ref}


class ModelFile(_Strict):
    """A file of a local model the harness downloads (stories 15 and 16: embedding,
    reranker): where to download it, where it goes under `models_dir()`, its size in bytes
    and, when declared, its sha256 (empty: not checked)."""

    url: str
    path: str = Field(min_length=1)
    size: int = Field(gt=0)
    sha256: str = Field(default="", pattern=r"^([0-9a-fA-F]{64})?$")

    @field_validator("url")
    @classmethod
    def _https(cls, value: str) -> str:
        parts = urlsplit(value)
        host = parts.hostname or ""
        if parts.scheme != "https" and not (parts.scheme == "http" and is_loopback(host)):
            raise ValueError("url must be https (http for the loopback only)")
        if not host:
            raise ValueError("url needs a host")
        return value

    @field_validator("path")
    @classmethod
    def _inside_models_dir(cls, value: str) -> str:
        return _relative_path(value)


def _relative_path(value: str) -> str:
    """A path relative to `models_dir()` that stays inside it, read as a Windows and as a
    POSIX path alike (« \\x », « C:x », « /x » and « .. » refused everywhere)."""
    for path in (PureWindowsPath(value), PurePosixPath(value)):
        if path.is_absolute() or path.drive or path.root or ".." in path.parts:
            raise ValueError("path must be relative to the models folder, without '..'")
    return value


class ModelFiles(_Strict):
    """A local model's name, licence and files (downloaded and identified by their size and
    sha256), and the one loaded."""

    id: str = Field(min_length=1)
    label_text: str = Field(min_length=1, validation_alias=_text_alias("label"))
    license: str = Field(min_length=1)
    load_path: str = Field(min_length=1)
    files: list[ModelFile] = Field(min_length=1)

    @field_validator("load_path")
    @classmethod
    def _inside_models_dir(cls, value: str) -> str:
        return _relative_path(value)

    @model_validator(mode="after")
    def _load_path_is_declared(self) -> Self:
        """The file loaded is one of `files`: its size (and sha256) identify the model."""
        if PurePosixPath(self.load_path) not in {PurePosixPath(f.path) for f in self.files}:
            raise ValueError("load_path must be one of files[].path")
        return self

    @property
    def load_file(self) -> ModelFile:
        return next(f for f in self.files if PurePosixPath(f.path) == PurePosixPath(self.load_path))


class WitnessModel(ModelFiles):
    """S3: `[llm_lab.witness]` of `harness-lab.toml`, the LLM workshop's witness model."""


class SetupChatModel(ModelFiles):
    """U6: `[setup.chat_model]` of `harness-lab.toml`, the installer's chat model (Qwen3.5-2B):
    its size and sha256 are required, as `install.ps1` and `install.sh` check them."""

    @model_validator(mode="after")
    def _pinned(self) -> Self:
        if any(not f.sha256 for f in self.files):
            raise ValueError("files need a sha256")
        return self


class LayerModel(ModelFiles):
    """S24: one of `[[llm_lab.layer_models]]`, a larger model whose layers are read on the
    learner's text. Megabytes measured with `use_mmap=False`: `cost_mb` the peak of RSS its load
    adds, `share_mb` what its release surely gives back."""

    cost_mb: int = Field(gt=0)
    share_mb: int = Field(gt=0)

    @model_validator(mode="after")
    def _share_within_cost(self) -> Self:
        if self.share_mb > self.cost_mb:
            raise ValueError("share_mb must not exceed cost_mb")
        return self


class LocalModelSpec(ModelFiles):
    """What `[rag.embedding]` and `[rag.reranker]` share: `ModelFiles`, and the RSS story 12
    measured when declared. Only the `llama_cpp` backend has an adapter."""

    backend: Literal["llama_cpp"]
    max_tokens: int = Field(gt=0)
    measured_rss_mb: int | None = Field(default=None, gt=0)


class EmbeddingModel(LocalModelSpec):
    """`[rag.embedding]` (story 15): the single place that names the embedding model, with
    the values of story 12's verdict."""

    dims: int = Field(gt=0)
    query_prefix: str = ""
    passage_prefix: str = ""
    # J6: the time one excerpt takes to embed at the brick's index build, measured on the target
    # PC; read when this model never built the index here (the rebuild's estimate).
    measured_ms_per_chunk: int | None = Field(default=None, gt=0)


# J5 (SPEC contract 3): the categories `settings.json` `active_models` may name (embedding and
# compression come with J6 and the compression lot; S15: the injection guardrail's model, the
# only guardrail with a choice).
ACTIVE_MODEL_CATEGORIES = (
    "embedding",
    "reranking",
    "decision",
    "compression",
    "guardrail_injection",
)
# J9: beside them in `active_models`, the id last chosen as a cloud embedding.
CLOUD_EMBEDDING_CHOICE = "embedding_cloud"

# Lot 5c-1: `[[rag_lab.embeddings]]`, the workshop's own embedding models: their id is an
# option of the Embedding stage, never one of its other options, at most this long. Lot 5c-2:
# `[[rag_lab.rerankers]]`, the same for the Reranking stage, whose only option is `declared`.
RAG_LAB_RESERVED_IDS = ("declared", "fastembed")
RAG_LAB_RERANKER_RESERVED_IDS = ("declared",)
RAG_LAB_ID_MAX = 32


def _stays_under(folder: Path, relative: str) -> bool:
    """J2: the resolved path of a file (symlinks and `..` followed) stays under `folder`."""
    target = (folder.parent.parent / relative).resolve()
    return target.is_relative_to(folder.resolve())


def _host_ok(url: str, hosts: list[str], is_host_allowed: Callable[[str, list[str]], bool]) -> bool:
    """J2: `url` is https on a host of `[net].allowed_hosts` (the one list, AD-15). The
    loopback, that `net` always lets through, is no Hugging Face host: refused here."""
    parts = urlsplit(url)
    host = parts.hostname
    return (
        parts.scheme == "https"
        and bool(host)
        and not is_loopback(host)
        and is_host_allowed(host, hosts)
    )


def _under(path: str, folder: str) -> bool:
    """Lot 5c-1: a path of the models folder under `folder/` (« . » is not: no part)."""
    parts = PureWindowsPath(path).parts
    return bool(parts) and parts[0].casefold() == folder


PROMPT_GUARD_ID = "llama-prompt-guard-2-22m"
NEURALTRUST_ID = "neuraltrust-prompt-guard-small"
# S15: the injection classifiers that need neither a licence to accept nor a token. A closed
# list of ids: the free text of `license` decides nothing, and Prompt Guard is never in it.
UNGATED_INJECTION_IDS = (NEURALTRUST_ID,)
# Proper nouns, never translated: how a sentence names them (`label_text` is the card's).
_GUARDRAIL_NAMES = {
    NEURALTRUST_ID: "NeuralTrust Prompt Guard",
    PROMPT_GUARD_ID: "Prompt Guard 2",
}
_REVISION = "{revision}"


class GuardrailModel(_Strict):
    """J2: a classifier of the guardrails brick (`[[guardrails.models]]`): an injection one
    (Prompt Guard 2, gated: `gated_probe` is the small file of Meta's repository asked with
    the token before any weight; S15: NeuralTrust's, free) or the toxicity one. Files are
    relative to `models_dir()`. `revision`: the commit that `{revision}` stands for in the
    urls, so that it is written once."""

    id: str = Field(min_length=1)
    guardrail: Literal["injection", "toxicity"]
    label_text: str = Field(min_length=1, validation_alias=_text_alias("label"))
    license: str | None = Field(default=None, min_length=1)
    measured_rss_mb: int | None = Field(default=None, gt=0)
    files: list[ModelFile] = Field(min_length=1)
    gated_probe: str | None = None  # injection only; ignored for toxicity
    revision: str | None = Field(default=None, pattern=r"^[0-9a-f]{40}$")

    @model_validator(mode="after")
    def _urls_at_the_revision(self) -> Self:
        if self.revision is None and any(_REVISION in f.url for f in self.files):
            raise ValueError("a url names {revision}: declare it")
        if self.revision is not None:
            self.files = [
                f.model_copy(update={"url": f.url.replace(_REVISION, self.revision)})
                for f in self.files
            ]
        return self

    @property
    def gated(self) -> bool:
        """A licence to accept and a token: every injection model but the closed list's."""
        return self.guardrail == "injection" and self.id not in UNGATED_INJECTION_IDS

    @property
    def name_text(self) -> str:
        return _GUARDRAIL_NAMES.get(self.id, self.label_text)

    def file_ending(self, suffix: str) -> ModelFile:
        """The declared file whose name ends with `suffix` (`tokenizer.json`, `.onnx`)."""
        return next(f for f in self.files if f.path.endswith(suffix))


GUARDRAIL_ID_MAX = 32


class RerankerModel(LocalModelSpec):
    """`[rag.reranker]` (story 16): the single place that names the reranking model, with
    the values of story 12's verdict. `max_tokens`: one query-excerpt pair."""

    max_tokens: int = Field(gt=8)


class DecisionModel(LocalModelSpec):
    """V1.2 story 8 (CAP-6): `[rag_lab.decision.classifier]`, System One's local classifier
    (deberta_xsmall, a zero-shot NLI in ONNX run by the extra `decision`): its ONNX file
    (`load_path`), its tokenizer and its config, all three among `files`."""

    backend: Literal["onnx"]  # type: ignore[assignment]
    tokenizer_path: str = Field(min_length=1)
    config_path: str = Field(min_length=1)

    @model_validator(mode="after")
    def _paths_are_declared(self) -> DecisionModel:
        declared = {PurePosixPath(f.path) for f in self.files}
        for value in (self.tokenizer_path, self.config_path):
            _relative_path(value)
            if PurePosixPath(value) not in declared:
                raise ValueError("tokenizer_path and config_path must be among files[].path")
        return self


# V1.2 story 8: the decision API's model of each System One role, the bench's choices.
DECISION_ROLES = ("router", "filter", "grounding")
DECISION_DEFAULT_MODELS = {
    "router": "typesafe/jev-1.14",
    "filter": "perplexity/pplx-decider-flash-v1.2",
    "grounding": "typesafe/jev-1.14",
}


class FastembedModel(_Strict):
    """`[rag_lab.fastembed]` (story 30): an optional embedding model of the RAG workshop, run
    by fastembed (ONNX), never downloaded by HarnessLab: its files lie under
    `models_dir()/fastembed`, opened with `local_files_only`."""

    model_name: str = Field(min_length=1)
    dims: int = Field(gt=0)
    label_text: str = Field(min_length=1, validation_alias=_text_alias("label"))
    # The model's own folder under `models/fastembed`, as fastembed's cache names it; by
    # default `models--{model_name, « / » as « -- »}`.
    folder: str | None = Field(default=None, min_length=1)

    @field_validator("folder")
    @classmethod
    def _inside_fastembed_dir(cls, value: str | None) -> str | None:
        return None if value is None else _relative_path(value)

    @property
    def folder_name(self) -> str:
        return self.folder or "models--" + self.model_name.replace("/", "--")


def _merge_cloud_models(base: Any, override: Any) -> list[Any]:
    """AD-20: `[[cloud.models]]` entries merge by `id`, field by field, on the raw dicts; so do
    `[[cloud.providers]]` entries (C1)."""
    merged: dict[Any, Any] = {}
    entries = [
        *(base if isinstance(base, list) else []),
        *(override if isinstance(override, list) else []),
    ]
    for n, entry in enumerate(entries):
        key = entry.get("id", f"#{n}") if isinstance(entry, dict) else f"#{n}"
        previous = merged.get(key)
        both = isinstance(previous, dict) and isinstance(entry, dict)
        merged[key] = _deep_merge(previous, entry) if both else entry
    return list(merged.values())


_MIB = 1024 * 1024
_GIB = 1024 * _MIB
DEFAULT_BUDGET_MB = 4096  # AD-8, NFR-2: `[memory] budget_mb`, the cap in `dynamic` mode
DEFAULT_BUDGET_RAM_RATIO = 0.6  # story 24: `[memory] budget_ram_ratio`
BUDGET_RAM_RATIO_BOUNDS = (0.1, 0.9)
DEFAULT_BUDGET_TOTAL_RATIO = 0.25  # B1: `[memory] budget_total_ratio`, the cap's share of the RAM
BUDGET_TOTAL_RATIO_BOUNDS = (0.1, 0.5)
BUDGET_MIN_CAP_MB = DEFAULT_BUDGET_MB  # B1: the proportional cap never goes below it
BUDGET_FLOOR_MB = 512  # story 24: the dynamic budget never goes below it (nor above the cap)


def system_memory() -> tuple[int, int]:
    """Story 24: the machine's RAM, total and available, in bytes (`psutil`). Raises when
    the OS does not say it; tests replace this function."""
    import psutil  # opens no connection; imported here to keep `config` light at import

    memory = psutil.virtual_memory()
    return int(memory.total), int(memory.available)


def starter_key(text: str) -> str:
    """A3: a model's name or the starter fragment compared without case nor punctuation, so
    `qwen3-4b` matches « Qwen3 4B Instruct » and `qwen3:4b`."""
    return "".join(ch for ch in text.casefold() if ch.isalnum())


def mo_fr(n: int, lang: str = "fr") -> str:
    """Bytes in Mo, rounded, French thousands separator: « 4 096 » (the unit apart); in
    `lang`'s style for another language (languages 5/5)."""
    if lang != DEFAULT_LANGUAGE:
        from harness_lab.messages import number

        return number(round(n / _MIB), lang)
    return f"{round(n / _MIB):,}".replace(",", "\u202f")


def go_fr(n: int, lang: str = "fr") -> str:
    """Bytes in Go, one decimal, French decimal comma: « 3,1 Go » (« 3.1 GB » in `en`)."""
    from harness_lab.messages import msg, number

    value = (
        f"{n / _GIB:.1f}".replace(".", ",")
        if lang == DEFAULT_LANGUAGE
        else number(n / _GIB, lang, 1)
    )
    return f"{value} {msg('common.units.gb', lang)}"


def size_fr(n: int, lang: str = "fr") -> str:
    """Lot E (E3): « 210 Mo » under 1 Go, « 3,1 Go » from there on."""
    return _with_mo(n, lang) if n < _GIB else go_fr(n, lang)


def _with_mo(n: int, lang: str = "fr") -> str:
    from harness_lab.messages import msg

    return f"{mo_fr(n, lang)} {msg('common.units.mb', lang)}"


def _percent_fr(ratio: float, lang: str = "fr") -> str:
    """« 60 % », « 62,5 % »; « 60% », « 62.5% » in English, « 60 % », « 62,5 % » in German."""
    text = f"{ratio * 100:.1f}".rstrip("0").rstrip(".")
    if lang == "en":
        return f"{text}%"
    return text.replace(".", ",") + "\u00a0%"


@dataclass(frozen=True)
class MemoryBudget:
    """Story 24 (AD-8, NFR-2): HarnessLab's memory budget, computed once at launch.

    `dynamic` (default): `min(cap, max(floor, ratio × RAM available at launch))`; `fixed`:
    the cap itself (`[memory] budget_mb`). `ram_limited`: the RAM, not the cap, set it;
    `floored`: the RAM share was below `BUDGET_FLOOR_MB`. `measured`: the RAM could be read
    (else the budget is the cap)."""

    bytes: int
    mode: Literal["dynamic", "fixed"]
    cap_bytes: int
    ratio: float
    total_bytes: int | None = None
    available_bytes: int | None = None
    ram_limited: bool = False
    measured: bool = False
    floored: bool = False
    # B1: where the cap comes from: `[memory] budget_mb` written by the user ("setting"), the
    # 4 096 Mo minimum ("default": also when 25 % of the RAM is not above it, so a 16 Go PC
    # keeps the 2.1.1 messages), or the share of the total RAM ("ram_total").
    cap_source: Literal["setting", "default", "ram_total"] = "default"
    total_ratio: float = DEFAULT_BUDGET_TOTAL_RATIO
    # B2: the graphics cards seen at launch (`[memory] gpu = "auto"`), or `gpu_mode == "off"`.
    gpus: tuple[GpuInfo, ...] = ()
    gpu_mode: Literal["auto", "off"] = "auto"

    @property
    def vram_free_bytes(self) -> int | None:
        """B2: the free video memory, summed over the cards that say it; `None` if none does."""
        known = [g.free_bytes for g in self.gpus if g.free_bytes is not None]
        return sum(known) if known else None

    def gpu_fr(self, lang: str = "fr") -> str:
        """B2: the graphics card(s) seen, for the diagnostic's `memory` line, in `lang`."""
        from harness_lab.messages import msg

        def t(key: str, **kw: Any) -> str:
            return msg(f"config.budget.gpu.{key}", lang, **kw)

        if self.gpu_mode == "off":
            return t("ignored")
        if not self.gpus:
            return t("none")
        items = []
        for g in self.gpus:
            if g.total_bytes is None:
                items.append(t("unknown", name=g.name))
            elif g.free_bytes is None:
                items.append(t("total_only", name=g.name, total=_with_mo(g.total_bytes, lang)))
            else:
                items.append(
                    t(
                        "item",
                        name=g.name,
                        total=_with_mo(g.total_bytes, lang),
                        free=_with_mo(g.free_bytes, lang),
                    )
                )
        return t("many" if len(items) > 1 else "one", cards=t("sep").join(items))

    def calc_fr(self, lang: str = "fr") -> str:
        """How the budget was reached, in Mo (the diagnostic), in `lang` (French by
        default; languages 5/5)."""
        from harness_lab.messages import msg

        def t(key: str, **kw: Any) -> str:
            return msg(f"config.budget.calc.{key}", lang, **kw)

        cap = t("cap", size=_with_mo(self.cap_bytes, lang))
        if self.cap_source == "ram_total" and self.total_bytes:
            cap = t(
                "cap_ram_total",
                size=_with_mo(self.cap_bytes, lang),
                percent=_percent_fr(self.total_ratio, lang),
                total=go_fr(self.total_bytes, lang),
            )
        if self.mode == "fixed":
            return t("fixed", cap=cap)
        if not self.measured or self.available_bytes is None:
            return t("not_measured", cap=cap)
        share = t(
            "share",
            percent=_percent_fr(self.ratio, lang),
            available=_with_mo(self.available_bytes, lang),
        )
        total = t("total", total=_with_mo(self.total_bytes, lang)) if self.total_bytes else ""
        part = f"({_with_mo(int(self.ratio * self.available_bytes), lang)})"
        if self.floored:
            return t("floored", share=share, part=part, total=total, floor=BUDGET_FLOOR_MB)
        if self.ram_limited:
            return t("ram_limited", share=share, part=part, total=total, cap=cap)
        return t("capped", share=share, part=part, total=total, cap=cap)

    def short_fr(self, fmt: Callable[..., str] = size_fr, lang: str = "fr") -> str:
        """The calculation in short, for a refusal (one unit: `fmt`, called with `lang`
        in another language): « = plafond [memory] budget_mb », « = 60 % des 7,2 Go de RAM
        disponibles au lancement »."""
        from harness_lab.messages import msg

        if self.mode == "fixed":
            return msg("config.budget.short.fixed", lang)
        if not self.measured or self.available_bytes is None:
            return msg("config.budget.short.not_measured", lang)
        if self.floored:
            return msg("config.budget.short.floored", lang)
        if self.ram_limited:
            available = (
                fmt(self.available_bytes)
                if lang == DEFAULT_LANGUAGE
                else fmt(self.available_bytes, lang)
            )
            return msg(
                "config.budget.short.ram_limited",
                lang,
                percent=_percent_fr(self.ratio, lang),
                available=available,
            )
        if self.cap_source == "ram_total" and self.total_bytes:
            return msg(
                "config.budget.short.capped_ram_total",
                lang,
                size=_with_mo(self.cap_bytes, lang),
                percent=_percent_fr(self.total_ratio, lang),
                total=go_fr(self.total_bytes, lang),
            )
        return msg("config.budget.short.capped", lang)


def compute_memory_budget(
    mode: str,
    cap_mb: int | None,
    ratio: float,
    total_ratio: float = DEFAULT_BUDGET_TOTAL_RATIO,
) -> MemoryBudget:
    """Story 24: the budget from the `[memory]` settings (already bounded) and the RAM read
    now. The RAM unreadable (or said to be 0): the cap, said in the calculation.

    B1: `cap_mb` is the cap the user wrote (`[memory] budget_mb`); `None` (dynamic): the cap is
    `max(BUDGET_MIN_CAP_MB, total_ratio × total RAM)`, 4 096 Mo when the RAM is unreadable."""
    fixed = mode == "fixed"
    try:
        total, available = system_memory()
    except Exception:  # noqa: BLE001 - any failure of the OS reading: the cap, never a crash
        total = available = 0
    cap_source: Literal["setting", "default", "ram_total"]
    if cap_mb is not None:
        cap, cap_source = max(1, cap_mb) * _MIB, "setting"
    else:
        cap, cap_source = BUDGET_MIN_CAP_MB * _MIB, "default"
        if not fixed and total > 0 and int(total_ratio * total) > cap:
            cap, cap_source = int(total_ratio * total) // _MIB * _MIB, "ram_total"
    kept = {"cap_source": cap_source, "total_ratio": total_ratio}
    if available <= 0:
        return MemoryBudget(
            bytes=cap,
            mode="fixed" if fixed else "dynamic",
            cap_bytes=cap,
            ratio=ratio,
            # the total read, for the « = 25 % des 32 Go » of a proportional cap
            total_bytes=total if total > 0 else None,
            **kept,
        )
    total = total if total > 0 else None
    if fixed:  # the RAM is read for the diagnostic only
        return MemoryBudget(
            bytes=cap,
            mode="fixed",
            cap_bytes=cap,
            ratio=ratio,
            total_bytes=total,
            available_bytes=available,
            measured=True,
            **kept,
        )
    part = int(ratio * available)
    floor = BUDGET_FLOOR_MB * _MIB
    return MemoryBudget(
        bytes=min(cap, max(floor, part)),
        mode="dynamic",
        cap_bytes=cap,
        ratio=ratio,
        total_bytes=total,
        available_bytes=available,
        ram_limited=part < cap,
        measured=True,
        floored=part < floor < cap,
        **kept,
    )


# V1.2 story 16 (CAP-12): model keys `[otel] auth_env` may never name (the decision's
# `rag.decision.KEY_ENV`, the Hub token); the cloud entries' `key_env` are added at read time.
_MODEL_KEY_ENVS = frozenset({"OPENROUTER_API_KEY", "HF_TOKEN"})


@dataclass(frozen=True)
class UserDocsLimits:
    """Q1: `[user_docs]`, the bounds of « Mes documents »."""

    formats: tuple[str, ...]
    max_files: int
    max_file_mb: int
    max_total_chars: int
    extract_timeout_s: float

    @property
    def max_file_bytes(self) -> int:
        return self.max_file_mb * _MIB


USER_DOCS_FORMATS = ("txt", "md", "docx")  # what the reader knows; the PDF comes with Q18


@dataclass(frozen=True)
class Config:
    """Merged configuration: harness-lab.toml defaults overridden by settings.json."""

    values: dict[str, Any] = field(default_factory=dict)
    shipped_unreadable: bool = False  # harness-lab.toml exists but could not be parsed (J2)
    settings_unreadable: bool = False  # S21: likewise settings.json, whose prices are not read

    def get(self, *path: str, default: Any = None) -> Any:
        node: Any = self.values
        for key in path:
            if not isinstance(node, dict) or key not in node:
                return default
            node = node[key]
        return node

    @property
    def port(self) -> int:
        try:
            return int(self.get("server", "port", default=8420))
        except (TypeError, ValueError):
            return 8420

    @property
    def allowed_hosts(self) -> list[str]:
        """AD-15: the configured hosts, plus the host of every enabled cloud provider (C1: its
        model list needs it, even without an enabled model) and of every enabled cloud model."""
        hosts = list(self.get("net", "allowed_hosts", default=[]))
        for host in [p.host for p in self.cloud_providers] + [m.host for m in self.cloud_models[0]]:
            if host not in hosts:
                hosts.append(host)
        # V1.2 story 16 (CAP-12): the OTLP collector's host, allowed only by its URL set.
        otel = self.otel_endpoint
        otel_host = urlsplit(otel).hostname if otel else None
        return hosts + [otel_host] if otel_host and otel_host not in hosts else hosts

    @property
    def starter_model(self) -> str:
        """A3 (Mo-01): `[models] starter`, the fragment naming the model the « Modèles » page marks
        « pour débuter » (see `starter_key`). Empty when unset or not a text."""
        value = self.get("models", "starter", default="")
        return value.strip() if isinstance(value, str) else ""

    @property
    def otel_endpoint(self) -> str | None:
        """V1.2 story 16 (CAP-12): `[otel] endpoint`, the OTLP/HTTP collector's URL (a
        Langfuse, a Phoenix). `None` when unset, empty or not an http(s) URL with a host:
        nothing leaves the workstation then."""
        value = self.get("otel", "endpoint", default="")
        if not isinstance(value, str) or not value.strip():
            return None
        value = value.strip()
        try:
            parts = urlsplit(value)
            host = parts.hostname
        except ValueError:
            return None
        if parts.scheme not in ("http", "https") or not host or parts.username:
            return None
        if parts.query or parts.fragment:  # no token in the URL: `auth_env` carries it
            return None
        return value

    @property
    def otel_capture_content(self) -> bool:
        """`[otel] capture_content`: the question, the prompts and the answers in the spans
        (the GenAI conventions' opt-in content). Off unless set to `true` exactly."""
        return self.get("otel", "capture_content", default=False) is True

    @property
    def otel_auth_env(self) -> str | None:
        """`[otel] auth_env`: the environment variable whose value is the collector's
        `Authorization` header (Langfuse's Basic key). A name, never the value; `None` when
        unset, not a valid variable name, or the name of a model's key: a cloud entry's or
        a cloud provider's `key_env` (C1), `OPENROUTER_API_KEY` (the decision), `HF_TOKEN`, any
        `…_API_KEY` (never a cloud model's key sent to the collector)."""
        value = self.get("otel", "auth_env", default="")
        valid = isinstance(value, str) and value.isascii() and value.replace("_", "A").isalnum()
        if not valid or value[0].isdigit():
            return None
        entries = [
            entry
            for section in ("models", "providers")
            for entry in _as_list(self.get("cloud", section, default=[]))
        ]
        model_keys = {
            str(e["key_env"]).upper() for e in entries if isinstance(e, dict) and e.get("key_env")
        }
        name = value.upper()
        if name in _MODEL_KEY_ENVS or name in model_keys or name.endswith("_API_KEY"):
            return None
        return value

    @property
    def net_contact(self) -> str:
        """Lot D: `[net] contact` for the User-Agent; the default when missing or invalid
        (not a string, empty, longer than 200, or outside printable ASCII without parentheses,
        which would break the header's comment)."""
        value = self.get("net", "contact", default=None)
        if not isinstance(value, str):
            return DEFAULT_NET_CONTACT
        value = value.strip()
        valid = 0 < len(value) <= 200 and all(" " <= c <= "~" and c not in "()" for c in value)
        return value if valid else DEFAULT_NET_CONTACT

    @cached_property
    def _cloud_provider_table(self) -> tuple[dict[str, CloudProvider], list[str]]:
        """C1: every valid `[[cloud.providers]]` entry by id, enabled or not, and why each
        invalid one was left out."""
        table: dict[str, CloudProvider] = {}
        errors: list[str] = []
        for entry in _as_list(self.get("cloud", "providers", default=[])):
            name = entry.get("id", "?") if isinstance(entry, dict) else "?"
            try:
                provider = CloudProvider.model_validate(entry)
            except ValidationError as exc:
                errors.append(_rejected("config.cloud.provider_rejected", name, exc))
                continue
            table.setdefault(provider.id, provider)
        return table, errors

    @property
    def cloud_providers(self) -> list[CloudProvider]:
        """C1: the enabled, valid cloud providers, in their declaration order."""
        return [p for p in self._cloud_provider_table[0].values() if p.enabled]

    def cloud_provider(self, provider_id: str) -> CloudProvider | None:
        return next((p for p in self.cloud_providers if p.id == provider_id), None)

    @property
    def cloud_models(self) -> tuple[list[CloudModel], list[str]]:
        """The enabled, valid cloud models, and why each invalid entry (or provider) was left
        out (French). C1: an entry with a `provider_id` inherits from that provider before its
        validation (`_with_provider`); an unknown or invalid provider is an error, never
        ignored; a disabled provider leaves its models out. S21: each carries the price read
        again on this workstation, if any; why one was ignored ends the reasons."""
        valid, _, errors = self._cloud_model_table
        return valid, [*errors, *self.cloud_price_notes]

    @property
    def cloud_price_notes(self) -> list[str]:
        """S21: why a price saved in settings.json (`cloud_prices`) is not used."""
        return list(self._cloud_price_table[1].values())

    @cached_property
    def _cloud_price_table(self) -> tuple[dict[str, CloudPricing], dict[str, str]]:
        """S21: the declared price of each cloud model, by id, and why a saved one was ignored
        (by id; `""`, all of them). Built once, with the models: applies the saved prices."""
        from harness_lab.cloud_prices import PriceRefused, from_saved

        models = self._cloud_model_table[0]
        disabled = {m.id for m in self._cloud_model_table[1]}
        declared = {m.id: m.pricing for m in models if m.pricing is not None}
        saved = self.get("cloud_prices", default={})
        if self.settings_unreadable:
            return declared, {"": _message("cloud.price.settings_unreadable")}
        if not isinstance(saved, dict):
            return declared, {"": _message("cloud.price.all_ignored")}
        notes: dict[str, str] = {}
        by_id = {m.id: m for m in models}
        for model_id, raw in saved.items():
            entry = by_id.get(model_id)
            if entry is None:
                if model_id not in disabled:
                    notes[model_id] = _message("cloud.price.ignored_unknown", name=model_id)
                continue
            try:
                entry.pricing = from_saved(raw, entry, date.today())
            except PriceRefused as refused:
                notes[model_id] = _message(
                    "cloud.price.ignored", name=entry.model, reason=refused.message
                )
        return declared, notes

    def declared_price(self, model_id: str) -> CloudPricing | None:
        """S21: the price declared for a cloud model, whatever was read again here."""
        return self._cloud_price_table[0].get(model_id)

    @property
    def corrected_prices(self) -> list[CloudModel]:
        """S21: the models whose price in use, corrected here, is not the declared one."""
        from harness_lab.cloud_prices import fields_of

        declared = self._cloud_price_table[0]
        return [
            entry
            for entry in self._cloud_model_table[0]
            if entry.pricing is not None
            and entry.id in declared
            and fields_of(entry.pricing) != fields_of(declared[entry.id])
        ]

    def set_cloud_price(self, model_id: str, pricing: CloudPricing) -> None:
        """S21: `pricing` in place of the model's price, at once and everywhere: the engine, the
        session and the lists hold the very entry of `cloud_models`, changed in place."""
        notes = self._cloud_price_table[1]
        for entry in self._cloud_model_table[0]:
            if entry.id == model_id:
                entry.pricing = pricing
        notes.pop(model_id, None)
        notes.pop("", None)

    @cached_property
    def _cloud_model_table(self) -> tuple[list[CloudModel], list[CloudModel], list[str]]:
        """`cloud_models`, plus the valid entries left out as disabled (C3: a disabled
        declaration of a provider's model keeps it from being chosen from its list)."""
        providers, errors = self._cloud_provider_table
        errors = list(errors)
        valid: list[CloudModel] = []
        disabled: list[CloudModel] = []
        for entry in _as_list(self.get("cloud", "models", default=[])):
            name = entry.get("id", "?") if isinstance(entry, dict) else "?"
            provider_id = entry.get("provider_id") if isinstance(entry, dict) else None
            provider = providers.get(provider_id) if isinstance(provider_id, str) else None
            if provider_id is not None and provider is None:
                errors.append(
                    _message(
                        "config.cloud.unknown_provider",
                        name=name,
                        provider_id=str(provider_id),
                        known=", ".join(providers) or "—",
                    )
                )
                continue
            if isinstance(name, str) and any(name.startswith(f"{p}__") for p in providers):
                # C3: `<provider>__…` is the form of a catalog model's derived id
                # (`catalog_model_id`): a declaration of that form would mask one.
                errors.append(_message("config.cloud.reserved_id", name=name))
                continue
            try:
                model = CloudModel.model_validate(
                    _with_provider(entry, provider) if provider else entry
                )
            except ValidationError as exc:
                errors.append(_rejected("config.cloud_rejected", name, exc))
                continue
            enabled = model.enabled and (provider is None or provider.enabled)
            if enabled and all(m.id != model.id for m in valid):
                valid.append(model)
            elif not enabled:
                disabled.append(model)
        return valid, disabled, errors

    @cached_property
    def _cloud_embedding_table(self) -> tuple[list[CloudEmbedding], list[str], dict[str, str]]:
        """J9 (AD-40): the valid `[[cloud.embeddings]]` entries, why each other one was left out
        (an entry with `enabled = false` is no error), and that reason by id: an active choice
        left out stops the search, it never falls back to a local model. An id is unique among
        every embedding, local ones included, since the index names its model by it."""
        valid: list[CloudEmbedding] = []
        errors: list[str] = []
        set_aside: dict[str, str] = {}
        local, _ = self.rag_embedding
        taken = {*RAG_LAB_RESERVED_IDS, *(m.id for m in self.rag_lab_embeddings[0])}
        if local is not None:
            taken.add(local.id)
        for entry in _as_list(self.get("cloud", "embeddings", default=[])):
            raw = entry if isinstance(entry, dict) else {}
            name, provider_id = str(raw.get("id", "?")), str(raw.get("provider_id", "?"))
            provider = self._cloud_provider_table[0].get(provider_id)
            reason = None
            if raw.get("enabled") is False:
                set_aside.setdefault(name, _message("config.cloud_embedding.disabled", name=name))
                continue
            if provider is None or not provider.enabled:
                key = "unknown_provider" if provider is None else "provider_disabled"
                reason = _message(
                    f"config.cloud_embedding.{key}", name=name, provider_id=provider_id
                )
            elif name in taken:
                reason = _message("config.cloud_embedding.duplicate", name=name)
            else:
                try:
                    valid.append(CloudEmbedding.declared(entry, provider))
                    taken.add(name)
                except ValidationError as exc:
                    reason = _rejected("config.cloud_embedding.invalid", name, exc)
            if reason is not None:
                errors.append(reason)
                if name not in taken:
                    set_aside[name] = reason
        return valid, errors, set_aside

    @property
    def cloud_embeddings(self) -> tuple[list[CloudEmbedding], list[str]]:
        """J9: the cloud embeddings the RAG brick may use, and why each invalid one is not."""
        valid, errors, _ = self._cloud_embedding_table
        return valid, errors

    def cloud_embedding_set_aside(self, model_id: str) -> str | None:
        """J9: why the cloud embedding `model_id` cannot serve: declared but left out, or chosen
        as a cloud one and no longer declared; `None` otherwise."""
        reason = self._cloud_embedding_table[2].get(model_id)
        if reason is None and model_id == self.chosen_cloud_embedding:
            return _message("config.cloud_embedding.withdrawn", name=model_id)
        return reason

    @property
    def chosen_cloud_embedding(self) -> str | None:
        """J9: the id last made active as a cloud embedding (`active_models`, read now): once its
        declaration is gone, nothing else tells it from a local one."""
        raw = read_settings().get("active_models")
        value = raw.get(CLOUD_EMBEDDING_CHOICE) if isinstance(raw, dict) else None
        return value if isinstance(value, str) else None

    @property
    def cloud_models_disabled(self) -> list[CloudModel]:
        """C5a: the valid declarations left out as disabled (`enabled = false`)."""
        return self._cloud_model_table[1]

    def cloud_model(self, model_id: str) -> CloudModel | None:
        """A declared cloud model by its id; C3: else a catalog model by its derived id
        (`catalog_model_id`), read in its provider's saved list (no network call), `None`
        when that list no longer holds it."""
        found = next((m for m in self.cloud_models[0] if m.id == model_id), None)
        return found if found is not None else self._catalog_model(model_id)

    def _catalog_model(self, model_id: str) -> CloudModel | None:
        from harness_lab.models.cloud_catalog import cached_catalog

        for provider in self.cloud_providers:
            if not model_id.startswith(f"{provider.id}__"):
                continue
            state = cached_catalog(provider)
            for row in state.models if state is not None else ():
                if catalog_model_id(provider.id, row.id) == model_id:
                    try:
                        return self.cloud_model_for(provider.id, row.id)
                    except CloudChoiceRefused:
                        return None
        return None

    def _declared_for(self, provider_id: str, model_id: str) -> CloudModel | None:
        return next(
            (
                m
                for m in self.cloud_models[0]
                if m.provider_id == provider_id and m.model == model_id
            ),
            None,
        )

    def cloud_model_for(self, provider_id: str, model_id: str) -> CloudModel:
        """C3 (T4, CA4): the model `model_id` of the provider `provider_id`. A declared entry
        of that provider and model (a recommended one) is returned as it is, whatever the list
        says. Any other is built from the provider's last list read (`cached_catalog`, never a
        network call): refused (`CloudChoiceRefused`, with the reason) when the list was never
        read or no longer holds it, or when a declaration of that model is disabled."""
        provider = self.cloud_provider(provider_id)
        if provider is None:
            raise CloudChoiceRefused(
                _message("config.cloud.choice_no_provider", provider_id=provider_id)
            )
        declared = self._declared_for(provider_id, model_id)
        if declared is not None:
            return declared
        if any(
            m.provider_id == provider_id and m.model == model_id for m in self._cloud_model_table[1]
        ):  # a declaration with `enabled = false`: the operator set it aside
            raise CloudChoiceRefused(
                _message("config.cloud.choice_disabled", model=model_id, provider=provider.provider)
            )
        from harness_lab.models.cloud_catalog import cached_catalog, excluded_by_name

        state = cached_catalog(provider)
        if state is None:
            raise CloudChoiceRefused(
                _message("config.cloud.choice_never_read", provider=provider.provider)
            )
        row = next((m for m in state.models if m.id == model_id), None)
        if row is None:
            key = (  # T10: still listed by the provider, but not a text model
                "config.cloud.choice_excluded"
                if provider.catalog in ("openai", "gemini") and excluded_by_name(model_id)
                else "config.cloud.choice_withdrawn"
            )
            raise CloudChoiceRefused(_message(key, model=model_id, provider=provider.provider))
        fetched = state.fetched_at.date() if state.fetched_at is not None else None
        try:
            return catalog_cloud_model(provider, row, fetched)
        except ValidationError as exc:
            fields = ", ".join(".".join(str(p) for p in e["loc"]) for e in exc.errors())
            raise CloudChoiceRefused(
                _message(
                    "config.cloud.choice_invalid",
                    model=model_id,
                    provider=provider.provider,
                    fields=fields,
                )
            ) from None

    def cloud_ref(self, provider_id: str, model_id: str) -> str:
        """C3: the id `cloud_model` finds `(provider_id, model_id)` by: the declared entry's,
        else the derived one."""
        declared = self._declared_for(provider_id, model_id)
        return declared.id if declared is not None else catalog_model_id(provider_id, model_id)

    @property
    def cloud_last_models(self) -> dict[str, str]:
        """C3 (F4): the last model chosen by provider, `cloud_last_models` of settings.json."""
        value = self.get("cloud_last_models")
        if not isinstance(value, dict):
            return {}
        return {str(k): v for k, v in value.items() if isinstance(v, str) and v}

    def _float(self, *path: str, default: float, low: float, high: float) -> float:
        try:
            return min(high, max(low, float(self.get(*path, default=default))))
        except (TypeError, ValueError):
            return default

    @property
    def chars_per_token(self) -> float:
        return self._float("cloud", "chars_per_token", default=4.0, low=0.5, high=100.0)

    @property
    def estimate_ratio(self) -> float:
        return self._float("cloud", "estimate_ratio", default=1.0, low=0.8, high=1.5)

    @property
    def eur_per_usd(self) -> float:
        """FinOps: `[finops] eur_per_usd`, the rate the session's spend is converted at, in
        euros per dollar (0,86 by default, bounded to [0,5 ; 2]). A value that is not a finite
        number (unreadable, `nan`, `inf`) is the default, never clamped."""
        try:
            rate = float(self.get("finops", "eur_per_usd", default=DEFAULT_EUR_PER_USD))
        except (TypeError, ValueError):
            return DEFAULT_EUR_PER_USD
        return min(2.0, max(0.5, rate)) if math.isfinite(rate) else DEFAULT_EUR_PER_USD

    @property
    def eur_per_usd_checked(self) -> date | None:
        """J10: `[finops] eur_per_usd_checked`, the day `eur_per_usd` was read, shown with an
        estimate; `None` when absent or unreadable."""
        value = self.get("finops", "eur_per_usd_checked", default=None)
        try:
            return date.fromisoformat(str(value))
        except ValueError:
            return None

    @property
    def claude_cache(self) -> Literal["off", "5m", "1h"]:
        """V1.3 story 5: `[cloud] claude_cache`, Claude's prompt cache setting: `off`
        (default), `5m` or `1h`. Anything else (another text, a boolean, a number) is `off`."""
        value = self.get("cloud", "claude_cache", default="off")
        return value if value in ("5m", "1h") else "off"  # type: ignore[return-value]

    @property
    def max_session_usd(self) -> float:
        """FinOps (native providers 2/5, CAP-4): `[finops] max_session_usd`, the session's
        spending cap, in dollars (5 by default): a priced call is not sent once the session's
        total has reached it. A value that is not a finite number, or a negative one, is the
        default, and so is a boolean; no value turns the cap off."""
        value = self.get("finops", "max_session_usd", default=DEFAULT_MAX_SESSION_USD)
        if isinstance(value, bool):
            return DEFAULT_MAX_SESSION_USD
        try:
            cap = float(value)
        except (TypeError, ValueError, OverflowError):
            return DEFAULT_MAX_SESSION_USD
        return cap if math.isfinite(cap) and cap >= 0 else DEFAULT_MAX_SESSION_USD

    @property
    def local_gco2e_per_kwh(self) -> float:
        """GreenOps: `[greenops] local_gco2e_per_kwh`, the intensity a local call's energy is
        converted at, in g CO₂e per kWh (41,4 by default, bounded to [0 ; 2 000]). A value
        that is not a finite number is the default, never clamped."""
        try:
            value = float(
                self.get("greenops", "local_gco2e_per_kwh", default=DEFAULT_LOCAL_GCO2E_PER_KWH)
            )
        except (TypeError, ValueError):
            return DEFAULT_LOCAL_GCO2E_PER_KWH
        return min(2000.0, max(0.0, value)) if math.isfinite(value) else DEFAULT_LOCAL_GCO2E_PER_KWH

    @property
    def greenops_codecarbon_cost_bytes(self) -> int:
        """GreenOps (AD-8): what importing CodeCarbon (and pandas) is expected to add, counted
        once for the life of HarnessLab at its first use, `[greenops] codecarbon_cost_mb`."""
        return max(0, self._int("greenops", "codecarbon_cost_mb", default=80)) * 1024 * 1024

    @property
    def cloud_connect_timeout_s(self) -> float:
        return self._seconds("cloud", "connect_timeout_s", default=10.0)

    @property
    def cloud_read_timeout_s(self) -> float:
        return self._seconds("cloud", "read_timeout_s", default=60.0)

    @property
    def cloud_catalog_ttl_hours(self) -> float:
        """C2: how long a provider's saved model list stays fresh, `[cloud] catalog_ttl_hours`
        (24 by default; 0 reads it at every opening). Not a finite number >= 0: the default."""
        try:
            hours = float(self.get("cloud", "catalog_ttl_hours", default=24))
        except (TypeError, ValueError):
            return 24.0
        return hours if math.isfinite(hours) and hours >= 0 else 24.0

    @property
    def cloud_markers(self) -> list[str]:
        """AD-4, chat mode: template markers neutralized in every harness text."""
        return [str(m) for m in self.get("cloud", "neutralize_markers", default=[])]

    @property
    def connectivity_probe_host(self) -> str:
        return str(self.get("net", "connectivity_probe_host", default="huggingface.co"))

    @property
    def context_window(self) -> int:
        """`[context] window` (AD-9), `DEFAULT_WINDOW` by default. Story 26: a window chosen
        in the interface comes from `settings.json` (`context.window`), merged over
        `harness-lab.toml` by `load_config`; during the session, `AppSession.configured_window`
        is the one that holds. A boolean, a non-number, or a value not above `OUTPUT_RESERVE`
        gives `DEFAULT_WINDOW`."""
        value = self.get("context", "window", default=DEFAULT_WINDOW)
        if isinstance(value, bool):  # `true` is no window
            return DEFAULT_WINDOW
        try:
            window = int(value)
        except (TypeError, ValueError, OverflowError):
            return DEFAULT_WINDOW
        # A window no larger than the output reserve leaves no context (`usable` ≤ 0): the
        # default. Above it, a window up to `MAX_RESERVE` stays valid: the reasoning brick is
        # then unavailable (`reasoning_window_fr`), so `usable` stays positive.
        return window if window > OUTPUT_RESERVE else DEFAULT_WINDOW

    @cached_property
    def memory_budget(self) -> MemoryBudget:
        """AD-8, story 24: the memory budget, computed once per `Config` (the launch computes
        it right after loading the configuration, `cli.main`), shared by the diagnostic and
        the session: `[memory] budget_mode`
        (`dynamic` by default, an unknown mode too, or `fixed`), `budget_mb` (the cap, or
        the fixed value) and `budget_ram_ratio` (0,6, bounded to [0,1 ; 0,9])."""
        raw_mode = self.get("memory", "budget_mode", default="dynamic")
        mode = "fixed" if str(raw_mode).strip().lower() == "fixed" else "dynamic"
        low, high = BUDGET_RAM_RATIO_BOUNDS
        raw_ratio = self.get("memory", "budget_ram_ratio", default=DEFAULT_BUDGET_RAM_RATIO)
        ratio = (
            DEFAULT_BUDGET_RAM_RATIO
            if isinstance(raw_ratio, bool)
            else self._float(
                "memory", "budget_ram_ratio", default=DEFAULT_BUDGET_RAM_RATIO, low=low, high=high
            )
        )
        if not math.isfinite(ratio):
            ratio = DEFAULT_BUDGET_RAM_RATIO
        # B1: a `budget_mb` the user wrote is the cap; absent or invalid (`inf`, `true`, a text,
        # 0 or less): `None`, the cap follows the RAM (never a crash nor a 1 Mo budget).
        raw_cap = self.get("memory", "budget_mb", default=None)
        cap_mb: int | None
        try:
            cap_mb = None if raw_cap is None or isinstance(raw_cap, bool) else int(raw_cap)
        except (TypeError, ValueError, OverflowError):
            cap_mb = None
        if cap_mb is not None and cap_mb < 1:
            cap_mb = None
        low_t, high_t = BUDGET_TOTAL_RATIO_BOUNDS
        raw_total = self.get("memory", "budget_total_ratio", default=DEFAULT_BUDGET_TOTAL_RATIO)
        total_ratio = (
            DEFAULT_BUDGET_TOTAL_RATIO
            if isinstance(raw_total, bool)
            or (isinstance(raw_total, float) and not math.isfinite(raw_total))
            else self._float(
                "memory",
                "budget_total_ratio",
                default=DEFAULT_BUDGET_TOTAL_RATIO,
                low=low_t,
                high=high_t,
            )
        )
        budget = compute_memory_budget(mode, cap_mb, ratio, total_ratio)
        # B2: `[memory] gpu`: "auto" (default, an unknown value too) or "off" (nothing is called).
        if self.gpu_off:
            return dataclasses.replace(budget, gpu_mode="off")
        from harness_lab.models import gpu

        return dataclasses.replace(budget, gpus=tuple(gpu.detect_gpus()))

    @property
    def gpu_off(self) -> bool:
        """B2, B4: `[memory] gpu = "off"` (any other value, or none, is "auto")."""
        raw_gpu = self.get("memory", "gpu", default="auto")
        return isinstance(raw_gpu, str) and raw_gpu.strip().lower() == "off"

    @property
    def memory_budget_bytes(self) -> int:
        """AD-8: HarnessLab's memory budget in bytes (`memory_budget`)."""
        return self.memory_budget.bytes

    @property
    def load_margin_bytes(self) -> int:
        """AD-8: the margin added to a local model's estimated cost, `[memory] load_margin_mb`."""
        return max(0, self._int("memory", "load_margin_mb", default=256)) * 1024 * 1024

    @cached_property
    def rag_embedding(self) -> tuple[EmbeddingModel | None, str | None]:
        """Story 15: the `[rag.embedding]` model, or why its declaration is invalid (French)."""
        raw = self.get("rag", "embedding")
        if raw is None:
            return None, _message("config.rag_embedding.absent")
        try:
            return EmbeddingModel.model_validate(raw), None
        except ValidationError as exc:
            fields = ", ".join(
                ".".join(str(p) for p in e["loc"]) or "section" for e in exc.errors()
            )
            return None, _message("config.rag_embedding.invalid", fields=fields)

    @property
    def rag_top_k(self) -> int:
        """Story 15: the excerpts placed in the context at each turn, 1 to 20 (story 16: the
        reranker's candidates never exceed 20 either)."""
        return min(20, max(1, self._int("rag", "top_k", default=3)))

    @cached_property
    def rag_reranker(self) -> tuple[RerankerModel | None, str | None]:
        """Story 16: the `[rag.reranker]` model, or why its declaration is absent or invalid
        (French)."""
        raw = self.get("rag", "reranker")
        if raw is None:
            return None, _message("config.rag_reranker.absent")
        try:
            return RerankerModel.model_validate(raw), None
        except ValidationError as exc:
            fields = ", ".join(
                ".".join(str(p) for p in e["loc"]) or "section" for e in exc.errors()
            )
            return None, _message("config.rag_reranker.invalid", fields=fields)

    @property
    def rag_rerank_candidates(self) -> int:
        """Story 16: the candidates the embedding retains for the reranker, from `top_k` to
        20."""
        return max(self.rag_top_k, min(20, self._int("rag", "rerank_candidates", default=8)))

    @property
    def rag_chunk_max_chars(self) -> int:
        """Story 15: the largest excerpt the chunking makes, in characters."""
        return max(50, self._int("rag", "chunk_max_chars", default=700))

    @property
    def compression_min_chars(self) -> int:
        """Story 20: a shorter tool result or RAG excerpt is not given to the compressor."""
        return max(0, self._int("compression", "min_chars", default=300))

    @property
    def compression_cost_bytes(self) -> int:
        """Story 20 (AD-8): what loading Headroom is expected to add (lot J: 84 MB at peak on
        the target PC with `gpt-4`, plus 30 %; 107 MB at peak on Linux)."""
        return max(0, self._int("compression", "cost_mb", default=110)) * 1024 * 1024

    @cached_property
    def rag_lab_embeddings(self) -> tuple[list[EmbeddingModel], list[Message]]:
        """Lot 5c-1: the RAG workshop's own embedding models (`[[rag_lab.embeddings]]`, the
        schema of `[rag.embedding]`), each an option of its Embedding stage, and why each
        invalid entry was left out (a `Message`, rendered where it is shown): an id unique,
        at most 32 characters, neither an option of the workshop (`declared`, `fastembed`)
        nor the brick's id; its files under `embedding/` (never offered as chat models)."""
        brick, _ = self.rag_embedding
        return self._rag_lab_models(
            "embeddings", EmbeddingModel, "embedding", RAG_LAB_RESERVED_IDS, brick
        )

    def rag_lab_embedding(self, model_id: str) -> EmbeddingModel | None:
        """Lot 5c-1: a valid `[[rag_lab.embeddings]]` model by its id."""
        return next((m for m in self.rag_lab_embeddings[0] if m.id == model_id), None)

    @cached_property
    def rag_lab_rerankers(self) -> tuple[list[RerankerModel], list[Message]]:
        """Lot 5c-2: the RAG workshop's own reranking models (`[[rag_lab.rerankers]]`, the
        schema of `[rag.reranker]`), each an option of its Reranking stage, with the rules of
        `rag_lab_embeddings`: neither `declared` nor the brick's id, files under `reranker/`."""
        brick, _ = self.rag_reranker
        return self._rag_lab_models(
            "rerankers", RerankerModel, "reranker", RAG_LAB_RERANKER_RESERVED_IDS, brick
        )

    def rag_lab_reranker(self, model_id: str) -> RerankerModel | None:
        """Lot 5c-2: a valid `[[rag_lab.rerankers]]` model by its id."""
        return next((m for m in self.rag_lab_rerankers[0] if m.id == model_id), None)

    def _rag_lab_models[M: LocalModelSpec](
        self,
        section: str,
        schema: type[M],
        folder: str,
        reserved_ids: tuple[str, ...],
        brick: LocalModelSpec | None,
    ) -> tuple[list[M], list[Message]]:
        """Lots 5c-1 and 5c-2: the entries of `[[rag_lab.<section>]]` validated one by one
        against `schema`, and why each invalid one was left out (`config.rag_lab_<section>.*`):
        an id unique, at most 32 characters, neither one of `reserved_ids` nor the brick's;
        its files under `folder/`."""
        valid: list[M] = []
        errors: list[Message] = []
        reserved = {*reserved_ids, *([brick.id] if brick is not None else [])}
        raw = self.get("rag_lab", section, default=[])
        for n, entry in enumerate(raw if isinstance(raw, list) else [], start=1):
            name = entry.get("id", f"#{n}") if isinstance(entry, dict) else f"#{n}"
            try:
                model = schema.model_validate(entry)
            except ValidationError as exc:
                fields = ", ".join(
                    ".".join(str(p) for p in e["loc"]) or "entrée" for e in exc.errors()
                )
                errors.append(
                    _message(f"config.rag_lab_{section}.invalid", name=name, fields=fields)
                )
                continue
            paths = [model.load_path, *(f.path for f in model.files)]
            if len(model.id) > RAG_LAB_ID_MAX:
                why = "too_long"
            elif model.id in reserved:
                why = "reserved"
            elif any(m.id == model.id for m in valid):
                why = "duplicate"
            elif not all(_under(p, folder) for p in paths):
                why = "outside"
            else:
                valid.append(model)
                continue
            errors.append(
                _message(f"config.rag_lab_{section}.{why}", name=name, max=RAG_LAB_ID_MAX)
            )
        return valid, errors

    @cached_property
    def guardrail_models(self) -> tuple[list[GuardrailModel], list[Message]]:
        """J2: the guardrails' classifiers (`[[guardrails.models]]`, harness-lab.toml only) and
        why each invalid entry was left out. Never raises: an absent section or an unreadable
        file gives `([], [message])`, so the guardrails' cards say why they are greyed. An id
        unique and at most 32 characters; one toxicity model (the first valid wins), as many
        injection ones as declared (S15); every url (and the probe) on a host of
        `[net].allowed_hosts`; the files under the guardrail's own folder
        `guardrails/<kind>/`; a probe for injection, `UNGATED_INJECTION_IDS` excepted."""
        from harness_lab.net.guard import is_host_allowed

        raw = self.get("guardrails", "models")
        if not isinstance(raw, list) or not raw:
            key = "unreadable" if self.shipped_unreadable else "absent"
            return [], [_message(f"config.guardrail_models.{key}")]
        valid: list[GuardrailModel] = []
        errors: list[Message] = []
        hosts = self.allowed_hosts
        for n, entry in enumerate(raw, start=1):
            name = entry.get("id", f"#{n}") if isinstance(entry, dict) else f"#{n}"
            try:
                model = GuardrailModel.model_validate(entry)
            except ValidationError as exc:
                fields = ", ".join(
                    ".".join(str(p) for p in e["loc"]) or "entrée" for e in exc.errors()
                )
                errors.append(_message("config.guardrail_models.invalid", name=name, fields=fields))
                continue
            urls = [f.url for f in model.files]
            if model.gated:
                urls.append(model.gated_probe or "")
            if len(model.id) > GUARDRAIL_ID_MAX:
                why = "too_long"
            elif any(m.id == model.id for m in valid):
                why = "duplicate_id"
            elif model.guardrail != "injection" and any(
                m.guardrail == model.guardrail for m in valid
            ):
                why = "duplicate_type"
            elif model.gated and not model.gated_probe:
                why = "no_probe"
            elif not all(
                PureWindowsPath(f.path).parts[:2] == ("guardrails", model.guardrail)
                and len(PureWindowsPath(f.path).parts) > 2
                and _stays_under(models_dir() / "guardrails" / model.guardrail, f.path)
                for f in model.files
            ):
                why = "outside"
            elif not all(_host_ok(u, hosts, is_host_allowed) for u in urls):
                why = "host"
            else:
                valid.append(model)
                continue
            errors.append(
                _message(f"config.guardrail_models.{why}", name=name, max=GUARDRAIL_ID_MAX)
            )
        return valid, errors

    @property
    def toxicity_model(self) -> GuardrailModel | None:
        """J2: the valid toxicity classifier, the only one there can be."""
        return next((m for m in self.guardrail_models[0] if m.guardrail == "toxicity"), None)

    @property
    def injection_models(self) -> dict[str, GuardrailModel]:
        """S15: the injection classifiers by id. The order of the toml says nothing: which one
        serves is `active_models.resolve_injection`'s."""
        return {m.id: m for m in self.guardrail_models[0] if m.guardrail == "injection"}

    def guardrail_model_by_id(self, model_id: str) -> GuardrailModel | None:
        return next((m for m in self.guardrail_models[0] if m.id == model_id), None)

    @cached_property
    def rag_lab_fastembed(self) -> tuple[FastembedModel | None, str | None]:
        """Story 30: the workshop's fastembed model, or why there is none (French)."""
        raw = self.get("rag_lab", "fastembed")
        if raw is None:
            return None, _message("config.fastembed.absent")
        try:
            return FastembedModel.model_validate(raw), None
        except ValidationError as exc:
            fields = ", ".join(
                ".".join(str(p) for p in e["loc"]) or "section" for e in exc.errors()
            )
            return None, _message("config.fastembed.invalid", fields=fields)

    @property
    def rag_lab_faiss_cost_bytes(self) -> int:
        """Story 30 (AD-8): what importing FAISS is expected to add, `[rag_lab] faiss_cost_mb`
        (16 MB measured on Linux, 37 MB with numpy's first import)."""
        return max(0, self._int("rag_lab", "faiss_cost_mb", default=60)) * 1024 * 1024

    @cached_property
    def rag_lab_decision_classifier(self) -> tuple[DecisionModel | None, Message | None]:
        """V1.2 story 8: System One's local classifier (`[rag_lab.decision.classifier]`), or
        why its declaration is absent or invalid."""
        raw = self.get("rag_lab", "decision", "classifier")
        if raw is None:
            return None, _message("config.rag_lab_decision.absent")
        try:
            return DecisionModel.model_validate(raw), None
        except ValidationError as exc:
            fields = ", ".join(
                ".".join(str(p) for p in e["loc"]) or "section" for e in exc.errors()
            )
            return None, _message("config.rag_lab_decision.invalid", fields=fields)

    @cached_property
    def llm_witness(self) -> tuple[WitnessModel | None, Message | None]:
        """S3: the LLM workshop's witness model (`[llm_lab.witness]`), or why its declaration
        is absent or invalid."""
        raw = self.get("llm_lab", "witness")
        if raw is None:
            return None, _message("config.llm_witness.absent")
        try:
            return WitnessModel.model_validate(raw), None
        except ValidationError as exc:
            fields = ", ".join(
                ".".join(str(p) for p in e["loc"]) or "section" for e in exc.errors()
            )
            return None, _message("config.llm_witness.invalid", fields=fields)

    @cached_property
    def setup_chat_model(self) -> tuple[SetupChatModel | None, Message | None]:
        """U6: the chat model « Tout installer » fetches (`[setup.chat_model]`), or why its
        declaration is absent or invalid."""
        raw = self.get("setup", "chat_model")
        if raw is None:
            return None, _message("config.setup_chat_model.absent")
        try:
            return SetupChatModel.model_validate(raw), None
        except ValidationError as exc:
            fields = ", ".join(
                ".".join(str(p) for p in e["loc"]) or "section" for e in exc.errors()
            )
            return None, _message("config.setup_chat_model.invalid", fields=fields)

    @cached_property
    def llm_layer_models(self) -> tuple[list[LayerModel], list[Message]]:
        """S24: the larger models of `[[llm_lab.layer_models]]`, in the file's order, and why
        each invalid one was left out: neither the others nor the witness depend on it."""
        valid: list[LayerModel] = []
        errors: list[Message] = []
        witness = self.llm_witness[0]
        taken = {witness.id} if witness is not None else set()
        raw = self.get("llm_lab", "layer_models", default=[])
        for n, entry in enumerate(raw if isinstance(raw, list) else [], start=1):
            name = entry.get("id", f"#{n}") if isinstance(entry, dict) else f"#{n}"
            try:
                model = LayerModel.model_validate(entry)
            except ValidationError as exc:
                fields = ", ".join(
                    ".".join(str(p) for p in e["loc"]) or "section" for e in exc.errors()
                )
                errors.append(_message("config.llm_layer_models.invalid", name=name, fields=fields))
                continue
            if model.id in taken:
                errors.append(_message("config.llm_layer_models.duplicate", name=name))
                continue
            taken.add(model.id)
            valid.append(model)
        return valid, errors

    @property
    def rag_lab_decision_models(self) -> dict[str, str]:
        """V1.2 story 8: the decision API's model of each role (`[rag_lab.decision]`
        `router_model`, `filter_model`, `grounding_model`), the bench's choice by default."""
        out = {}
        for role in DECISION_ROLES:
            value = self.get("rag_lab", "decision", f"{role}_model")
            ok = isinstance(value, str) and 0 < len(value) <= 128
            out[role] = value if ok else DECISION_DEFAULT_MODELS[role]
        return out

    @property
    def rag_lab_fastembed_cost_bytes(self) -> int:
        """Story 30 (AD-8): what importing fastembed (and onnxruntime) is expected to add, for
        the life of HarnessLab, `[rag_lab] fastembed_cost_mb`; the model itself is counted
        apart, by its files' size, and released after each run."""
        return max(0, self._int("rag_lab", "fastembed_cost_mb", default=150)) * 1024 * 1024

    @property
    def rag_lab_lancedb_cost_bytes(self) -> int:
        """Story 30 (AD-8): what importing LanceDB (and pyarrow) is expected to add,
        `[rag_lab] lancedb_cost_mb` (104 to 121 MB measured on Linux)."""
        return max(0, self._int("rag_lab", "lancedb_cost_mb", default=180)) * 1024 * 1024

    def rag_index_path(self, lang: str = "fr") -> Path:
        """Story 15: the sqlite-vec index; a relative path is from the repository root.
        Languages (4/5): `[rag] index_path` as it is in French; in another language, its
        own index, `.{lang}` inserted before the extension (`rag_index.de.sqlite`)."""
        path = Path(str(self.get("rag", "index_path", default="data/rag_index.sqlite")))
        path = path if path.is_absolute() else repo_root() / path
        lang = as_language(lang)
        if lang == DEFAULT_LANGUAGE:
            return path
        return path.with_name(f"{path.stem}.{lang}{path.suffix}")

    @property
    def near_limit_ratio(self) -> float:
        try:
            return float(self.get("context", "near_limit_ratio", default=0.8))
        except (TypeError, ValueError):
            return 0.8

    @property
    def clear_ratio(self) -> float:
        """Spec v2-agents P6: the gauge's first tier, where the old tool results are cleared
        (automatically when the learner ticks the option), 0.05 to 0.95; 0.6 when unreadable.
        `near_limit_ratio` stays the second tier."""
        try:
            value = float(self.get("context", "clear_ratio", default=0.6))
        except (TypeError, ValueError):
            return 0.6
        return min(0.95, max(0.05, value)) if value == value else 0.6

    @property
    def compaction_max_tokens(self) -> int:
        """V1.4 story 4 (CAP-5): the output bound of the compaction's summary, 64 to 512."""
        return min(512, max(64, self._int("context", "compaction_max_tokens", default=256)))

    @property
    def compaction_keep(self) -> int:
        """V1.4 story 4: the recent exchanges both strategies keep outside an overflow, 1 to 5."""
        return min(5, max(1, self._int("context", "compaction_keep", default=2)))

    def _int(self, *path: str, default: int) -> int:
        try:
            return int(self.get(*path, default=default))
        except (TypeError, ValueError, OverflowError):  # `inf`: the default
            return default

    @property
    def tool_max_calls(self) -> int:
        """AD-10: model calls per turn in the main context."""
        return max(1, self._int("tools", "max_calls", default=6))

    @property
    def tool_max_retries(self) -> int:
        """AD-10: new attempts per turn after a refused call, counted in `tool_max_calls`."""
        return max(0, self._int("tools", "max_retries", default=2))

    @property
    def subagent_tools(self) -> list[str]:
        """Story 19 (AD-11): the tools the sub-agent may use, when enabled in the tools brick."""
        tools = self.get("subagent", "tools", default=["read_file", "fetch_page"])
        return [str(t) for t in tools] if isinstance(tools, list) else []

    @property
    def subagent_model(self) -> str:
        """L3: the target the sub-agent runs on at launch (`session/targets.py`), `active` for
        « same ». Anything else is kept as written: the session refuses what it cannot name,
        and never runs another model in its place."""
        value = str(self.get("subagent", "model", default="same")).strip()
        return "active" if value in ("", "same") else value

    @property
    def subagent_max_calls(self) -> int:
        """AD-10: the sub-agent's model calls per delegation, on a counter of its own."""
        return max(1, self._int("subagent", "max_calls", default=4))

    @property
    def fetch_page_hosts(self) -> list[str]:
        """The only hosts `fetch_page` may request, over https."""
        default = ["fr.wikipedia.org", "calendrier.api.gouv.fr"]
        return list(self.get("tools", "fetch_page_hosts", default=default))

    @property
    def fetch_page_max_chars(self) -> int:
        return max(1, self._int("tools", "fetch_page_max_chars", default=4000))

    @property
    def tool_result_max_tokens(self) -> int:
        """Lot B (N3): the most tokens a network or MCP tool's result may take, cut before the
        compression; a missing or non-integer value is the default, and 200 the floor."""
        default = DEFAULT_TOOL_RESULT_MAX_TOKENS
        raw = self.get("tools", "result_max_tokens", default=default)
        if isinstance(raw, bool) or (isinstance(raw, float) and not raw.is_integer()):
            return default
        return max(200, self._int("tools", "result_max_tokens", default=default))

    @property
    def reasoning_budget_tokens(self) -> int:
        """Lot C (N4), local mode: the reasoning tokens after which the harness closes the
        reasoning itself, the rest of the reserve going to the answer. A missing or
        non-integer value is the default; bounded so that the reasoning and the answer each
        keep at least 128 of the 1 536 tokens of the reserve."""
        default = DEFAULT_REASONING_BUDGET
        raw = self.get("reasoning", "budget_tokens", default=default)
        if isinstance(raw, bool) or (isinstance(raw, float) and not raw.is_integer()):
            return default
        value = self._int("reasoning", "budget_tokens", default=default)
        return min(MAX_RESERVE - MIN_REASONING_BUDGET, max(MIN_REASONING_BUDGET, value))

    @property
    def mcp_urls(self) -> dict[str, str]:
        """Public MCP servers (story 6): server id -> Streamable HTTP endpoint."""
        default = {
            "datagouv": "https://mcp.data.gouv.fr/mcp",
            "mslearn": "https://learn.microsoft.com/api/mcp",
        }
        return {**default, **dict(self.get("mcp", "urls", default={}))}

    def _seconds(self, *path: str, default: float) -> float:
        try:
            return max(0.1, float(self.get(*path, default=default)))
        except (TypeError, ValueError):
            return default

    @property
    def mcp_connect_timeout_s(self) -> float:
        return self._seconds("mcp", "connect_timeout_s", default=15.0)

    @property
    def mcp_call_timeout_s(self) -> float:
        return self._seconds("mcp", "call_timeout_s", default=30.0)

    @property
    def mcp_snapshot_drift_threshold(self) -> float:
        """AD-9: `[mcp] snapshot_drift_threshold`, the relative gap (0,2 = 20 %) between a
        public server's live `tools/list` and its snapshot above which a warning is shown:
        tools added or removed against the snapshot's count, or the weight of their
        documentation. Bounded to [0 ; 10]; a value that is not a finite number is 0,2."""
        default = 0.2
        raw = self.get("mcp", "snapshot_drift_threshold", default=default)
        if isinstance(raw, bool):
            return default
        try:
            value = float(raw)
        except (TypeError, ValueError):
            return default
        return min(10.0, max(0.0, value)) if math.isfinite(value) else default

    @property
    def model_server_connect_timeout_s(self) -> float:
        """Story 18: connecting to an already-running local server, `[model_servers]`."""
        return self._seconds("model_servers", "connect_timeout_s", default=2.0)

    @property
    def model_server_read_timeout_s(self) -> float:
        """Story 18: reading a local server's answer or stream, `[model_servers]`."""
        return self._seconds("model_servers", "read_timeout_s", default=300.0)

    @property
    def loopback_ports(self) -> dict[str, int]:
        """AD-7: the already-running local servers to probe, `[net.loopback_ports]`."""
        value = self.get("net", "loopback_ports", default=None)
        if not isinstance(value, dict):
            return {"ollama": 11434, "llama_server": 8080}
        ports = {}
        for name, port in value.items():
            try:
                number = int(port)
            except (TypeError, ValueError):
                continue
            if 1 <= number <= 65535:  # any other value would break the diagnostic's URLs
                ports[str(name)] = number
        return ports

    @property
    def language(self) -> str:
        """Languages (1/5): `language` of `settings.json`, one of `LANGUAGES`; `fr` otherwise."""
        return as_language(self.get("language"))

    @property
    def selected_model(self) -> dict[str, str] | None:
        """AD-20: `{kind: file|server|cloud, ref}`; a plain string (story 1b) is a file. C3: a
        catalog model is saved as `{kind: cloud, provider, model}`; read, it gains the `ref`
        `cloud_model` finds it by (`cloud_ref`) and keeps `provider` and `model`."""
        value = self.get("selected_model")
        if isinstance(value, dict) and value.get("kind") == "cloud" and not value.get("ref"):
            provider, model = value.get("provider"), value.get("model")
            if isinstance(provider, str) and provider and isinstance(model, str) and model:
                ref = self.cloud_ref(provider, model)
                return {"kind": "cloud", "ref": ref, "provider": provider, "model": model}
        if isinstance(value, dict) and value.get("kind") in ("file", "server", "cloud"):
            return {"kind": str(value["kind"]), "ref": str(value.get("ref") or "")}
        return {"kind": "file", "ref": str(value)} if isinstance(value, str) and value else None

    @property
    def user_docs(self) -> UserDocsLimits:
        """Q1: `[user_docs]`, each bound at least 1; a file of 50 MB at most."""
        listed = self.get("user_docs", "formats", default=None)
        listed = listed if isinstance(listed, list) else USER_DOCS_FORMATS
        return UserDocsLimits(
            formats=tuple(f for f in USER_DOCS_FORMATS if f in listed) or USER_DOCS_FORMATS,
            max_files=max(1, self._int("user_docs", "max_files", default=20)),
            max_file_mb=min(50, max(1, self._int("user_docs", "max_file_mb", default=5))),
            max_total_chars=max(1, self._int("user_docs", "max_total_chars", default=300_000)),
            extract_timeout_s=self._seconds("user_docs", "extract_timeout_s", default=30.0),
        )

    @property
    def active_models(self) -> dict[str, str]:
        """J5 (SPEC contract 3): `{category: id}` of `settings.json`, read at each call (the
        merged `values` are fixed at startup). Tolerant: a non-object, an unknown category, a
        reserved one (`guardrail_toxicity`) or a value that is no non-empty string is ignored."""
        raw = read_settings().get("active_models")
        if not isinstance(raw, dict):
            return {}
        return {
            key: value
            for key, value in raw.items()
            if key in ACTIVE_MODEL_CATEGORIES and isinstance(value, str) and value
        }


def cloud_window(entry: CloudModel, configured: int) -> tuple[int, str]:
    """AD-9: min(`window` or the configured window, `context`, `tpm // 2`), and its source."""
    options = [
        (entry.window, "override") if entry.window else (configured, "configured"),
        (entry.context, "native"),
    ]
    if entry.tpm:
        options.append((entry.tpm // 2, "tpm"))
    return min(options, key=lambda option: option[0])


def cloud_unavailable_fr(entry: CloudModel) -> str | None:
    """AD-9: why an entry cannot serve a turn whatever its key, `None` when it can."""
    if entry.tpm and entry.tpm // 2 <= MAX_RESERVE:
        return _message("config.cloud_quota", tpm=entry.tpm, reserve=MAX_RESERVE)
    return None


def _message(key: str, **kw: Any) -> str:
    """Languages (5/5): a reason as a `Message` (French as a text), rendered in the
    session's language where it is shown. Imported here: `messages` imports `config`."""
    from harness_lab.messages import Message

    return Message(key, **kw)


def estimate_tokens(text: str, chars_per_token: float) -> int:
    """AD-4, chat mode: tokens estimated from the characters of the original text."""
    return math.ceil(len(text) / chars_per_token) if text else 0


def load_config() -> Config:
    """Load harness-lab.toml, then overlay settings.json from the data dir."""
    defaults: dict[str, Any] = {}
    unreadable = False
    toml_path = repo_root() / "harness-lab.toml"
    if toml_path.exists():
        try:
            defaults = tomllib.loads(toml_path.read_text(encoding="utf-8"))
        except (tomllib.TOMLDecodeError, UnicodeDecodeError):
            defaults, unreadable = {}, True

    settings = _legacy_text_keys(read_settings())
    values = _deep_merge(defaults, settings)
    # AD-20: merged by `id`, `_deep_merge` replaces lists.
    for section in ("models", "providers", "embeddings"):
        entries = _merge_cloud_models(
            _cloud_list(defaults, section), _cloud_list(settings, section)
        )
        if entries:
            values["cloud"] = {**(values.get("cloud") or {}), section: entries}
    # Lots 5c-1 and 5c-2: the workshop's embedding and reranking models are harness-lab.toml's
    # only, never settings.json's.
    lab = values.get("rag_lab")
    shipped = defaults.get("rag_lab")
    for section in ("embeddings", "rerankers"):
        if isinstance(lab, dict) and section in lab:
            lab = {k: v for k, v in lab.items() if k != section}
            if isinstance(shipped, dict) and section in shipped:
                lab[section] = shipped[section]
            values["rag_lab"] = lab
    # J2: the guardrails' classifiers are harness-lab.toml's only, never settings.json's.
    shipped_guardrails = defaults.get("guardrails")
    if isinstance(values.get("guardrails"), dict) or isinstance(shipped_guardrails, dict):
        merged = {k: v for k, v in (values.get("guardrails") or {}).items() if k != "models"}
        if isinstance(shipped_guardrails, dict) and "models" in shipped_guardrails:
            merged["models"] = shipped_guardrails["models"]
        values["guardrails"] = merged
    # S3, S24: the witness and the larger models are harness-lab.toml's only: the recorded
    # measures and the memory figures describe those files.
    workshop, shipped_workshop = values.get("llm_lab"), defaults.get("llm_lab")
    if isinstance(workshop, dict) or isinstance(shipped_workshop, dict):
        kept = dict(workshop) if isinstance(workshop, dict) else {}
        for key in ("witness", "layer_models"):
            kept.pop(key, None)
            if isinstance(shipped_workshop, dict) and key in shipped_workshop:
                kept[key] = shipped_workshop[key]
        values["llm_lab"] = kept
    return Config(
        values=values,
        shipped_unreadable=unreadable,
        settings_unreadable=_settings_unreadable(),
    )


def _cloud_list(values: dict[str, Any], section: str = "models") -> Any:
    cloud = values.get("cloud")
    return cloud.get(section) if isinstance(cloud, dict) else None


def _as_list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


# settings.json has several writers (session, web intentions, probes) on several threads: one
# lock for reading and writing (on Windows, a reader holding the file would make the replace
# fail), and an atomic replace, so a reader never sees a truncated file and wipes it.
_SETTINGS_LOCK = threading.RLock()
# One writer at a time, from its read to its replace, in order of arrival. Readers never take
# it: a replace Windows refuses waits under this lock only, `_SETTINGS_LOCK` released.
_SETTINGS_WRITE_LOCK = threading.Lock()


def read_settings() -> dict[str, Any]:
    """The raw settings.json overrides; empty when absent or unreadable (not JSON, not UTF-8)."""
    path = settings_path()
    with _SETTINGS_LOCK:
        if not path.exists():
            return {}
        try:
            settings = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:  # JSONDecodeError, UnicodeDecodeError
            return {}
    return settings if isinstance(settings, dict) else {}


class SettingsUnreadable(OSError):
    """settings.json cannot be read before a write, which is then not attempted. `cause`: the
    system's words (no path), `None` when the content is no JSON object."""

    def __init__(self, message: str, cause: str | None = None) -> None:
        super().__init__(message)
        self.cause = cause


def _settings_for_write() -> dict[str, Any]:
    """settings.json read before a write. An existing file that is no JSON object (`read_settings`
    gives `{}`) raises OSError: rewriting it would lose its other keys (J5 review)."""
    path = settings_path()
    with _SETTINGS_LOCK:
        try:
            settings = read_settings()
            invalid = not settings and _settings_unreadable()
        except OSError as exc:
            cause = exc.strerror or type(exc).__name__
            raise SettingsUnreadable(f"{path.name} cannot be read: {cause}", cause) from exc
        if invalid:
            raise SettingsUnreadable(f"{path.name} is not a JSON object: left as it is")
    return settings


def _settings_unreadable() -> bool:
    """An existing settings.json that is no JSON object: `read_settings` gives `{}` for it."""
    path = settings_path()
    with _SETTINGS_LOCK:
        if not path.exists():
            return False
        try:
            return not isinstance(json.loads(path.read_text(encoding="utf-8")), dict)
        except ValueError:  # JSONDecodeError, UnicodeDecodeError
            return True


def save_setting(key: str, value: Any) -> None:
    """Read-modify-write one top-level key of settings.json, under `_SETTINGS_WRITE_LOCK`, by an
    atomic replace. Raises OSError on write failure, or when the existing file cannot be read
    (the file is then left as it was)."""
    with _SETTINGS_WRITE_LOCK:
        settings = _settings_for_write()
        settings[key] = value
        _write_settings(settings)


def merge_setting(key: str, entries: dict[str, Any]) -> None:
    """C3 (F4): adds `entries` to the object held by `key` (others kept; a non-object is
    replaced), the read and the write under `_SETTINGS_WRITE_LOCK`, by an atomic replace.
    Raises OSError on write failure, or when the existing file cannot be read."""
    with _SETTINGS_WRITE_LOCK:
        settings = _settings_for_write()
        current = settings.get(key)
        settings[key] = {**(current if isinstance(current, dict) else {}), **entries}
        _write_settings(settings)


def _write_settings(settings: dict[str, Any]) -> None:
    """The caller holds `_SETTINGS_WRITE_LOCK`."""
    _replace_file(
        settings_path(), json.dumps(settings, ensure_ascii=False, indent=2), _SETTINGS_LOCK
    )


# Windows refuses to replace a file another handle holds (antivirus, editor): about 1 s in all.
_REPLACE_RETRY_DELAYS = (0.01, 0.02, 0.04, 0.08, *(0.1,) * 9)
# A replace refuses a reader for about 1 ms (6 ms at most, measured): 18 ms in all, since a
# file that stays forbidden costs them at each read, once or more per model.
_READ_RETRY_DELAYS = (0.001, 0.002, 0.005, 0.01)


def _retry_locked[T](
    action: Callable[[], T],
    delays: tuple[float, ...],
    lasting: Callable[[], bool] = lambda: False,
) -> T:
    """`action()`, tried again on `PermissionError` unless `lasting()`; the last one is raised
    as it is."""
    for delay in delays:
        try:
            return action()
        except PermissionError:
            if lasting():
                raise
            time.sleep(delay)
    return action()


def _replace_file(
    path: Path, text: str, lock: contextlib.AbstractContextManager[Any] | None = None
) -> None:
    """An atomic replace of `path` by `text`, which may hold a secret: after a failure the
    temporary file is deleted, or emptied when it is itself held open. `lock` is held during
    each try, never between two. Raises OSError, at once for a read-only `path`."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")

    def replace() -> None:
        with lock or contextlib.nullcontext():
            os.replace(tmp, path)

    try:
        tmp.write_text(text, encoding="utf-8")
        _retry_locked(
            replace, _REPLACE_RETRY_DELAYS, lambda: path.exists() and not os.access(path, os.W_OK)
        )
    finally:
        try:
            _retry_locked(lambda: tmp.unlink(missing_ok=True), _READ_RETRY_DELAYS)
        except OSError:  # the first error is the one raised
            with contextlib.suppress(OSError):
                tmp.write_bytes(b"")


def content_dir() -> Path:
    """French pedagogical content shipped with the repo (AD-19)."""
    return repo_root() / "content"


# Languages (1/5, AD-19): French by default; English and German overlay it under
# `content/i18n/{lang}/`, with the same tree and file names.
LANGUAGES: tuple[str, ...] = ("fr", "en", "de")
DEFAULT_LANGUAGE = "fr"
# Each language written in itself, for the selector.
LANGUAGE_LABELS: dict[str, str] = {"fr": "Français", "en": "English", "de": "Deutsch"}


def as_language(value: Any) -> str:
    """`value` when it is one of `LANGUAGES`, else `DEFAULT_LANGUAGE`."""
    return value if isinstance(value, str) and value in LANGUAGES else DEFAULT_LANGUAGE


def current_language() -> str:
    """The language `settings.json` holds now (`fr` when absent, unknown or unreadable)."""
    try:
        return as_language(read_settings().get("language"))
    except OSError:
        return DEFAULT_LANGUAGE


# Densité de la page Modèles (F12): « compact » par défaut, « detailed » la présentation d'avant.
MODELS_VIEWS: tuple[str, ...] = ("compact", "detailed")
DEFAULT_MODELS_VIEW = "compact"


def current_models_view() -> str:
    """The `models_view` `settings.json` holds (`compact` when absent, unknown or unreadable)."""
    try:
        value = read_settings().get("models_view")
    except OSError:
        return DEFAULT_MODELS_VIEW
    return value if isinstance(value, str) and value in MODELS_VIEWS else DEFAULT_MODELS_VIEW


def localized_path(root: Path, rel: str | PurePosixPath, lang: str | None = None) -> Path:
    """`root/i18n/{lang}/{rel}` when that translation exists, else `root/{rel}` (French).
    `lang=None` reads the setting. The only resolution rule; `content_file` applies it."""
    lang = as_language(lang) if lang is not None else current_language()
    if lang != DEFAULT_LANGUAGE:
        translated = root / "i18n" / lang / rel
        if translated.is_file():
            return translated
    return root / rel


def content_file(rel: str | PurePosixPath, lang: str | None = None) -> Path:
    """The file `rel` of `content/` in `lang` (the setting's language when `None`): its
    translation under `content/i18n/{lang}/` when it exists, else the French file."""
    return localized_path(content_dir(), rel, lang)


def clear_content_caches() -> None:
    """Forget every content a loader keeps (`@cache`): after a change of language, each is
    read again from its file in the new language. The session keeps the others itself."""
    from harness_lab import cloud, messages, ui_texts
    from harness_lab.context import segments
    from harness_lab.mcp import lab as mcp_lab
    from harness_lab.models import catalog
    from harness_lab.rag import lab as rag_lab
    from harness_lab.session import llm_lab

    cloud.load_cloud_content.cache_clear()
    segments.load_labels.cache_clear()
    catalog.load_publishers.cache_clear()
    llm_lab.load_lab_content.cache_clear()  # type: ignore[attr-defined]
    rag_lab.load_lab_content.cache_clear()  # type: ignore[attr-defined]
    mcp_lab.load_lab_content.cache_clear()  # type: ignore[attr-defined]  # story 6
    ui_texts.load_ui_texts.cache_clear()  # languages (2/5)
    messages.clear_caches()  # languages (5/5)


def models_dir() -> Path:
    return data_dir() / "models"


def shown_path(path: Path | str) -> str:
    """F6 (R-07): a file or a folder as the learner reads it: from the data folder
    (`models/embedding`, as docs/installation.md names it), else from the repository
    (`data/rag_index.sqlite`), else its name alone; never an absolute or temporary path."""
    p = Path(path)
    for base in (data_dir(), repo_root()):
        try:
            relative = p.relative_to(base)
        except ValueError:
            continue
        if relative.parts:
            return relative.as_posix()
    return p.name


# An absolute path left in a library's message: `C:\…`, `C:/…`, `\\server\…`, `~/…`, `/a/b`.
_ABSOLUTE_PATH = re.compile(
    r"(?:(?<![A-Za-z])[A-Za-z]:(?:\\\\|\\|/)|(?<![\w\\])\\\\|~[\\/]|(?<![\w.~:/])/(?=[^\s/'\"]+/))"
    r"[^\s'\"<>|*?]*"
)
_REST = r"((?:\\\\|[\\/])[^\s'\"<>|*?]*)"


def _reduced(rest: str, keep: bool) -> str:
    """The rest of a path after a known folder: all of it (`a/b.gguf`) or its name alone."""
    parts = [p for p in re.split(r"[\\/]+", rest) if p]
    if keep:
        return "/".join(parts)
    return parts[-1] if parts else ""


def without_paths(text: str) -> str:
    """F6 (R-07): a library's message (`str(exc)`) with each path it names reduced: from the
    data folder or the repository as `shown_path` says, any other absolute path to its name."""
    import tempfile  # noqa: PLC0415 - only for this rare path

    # The data folder and the repository keep the rest (`models/x.gguf`); the temporary
    # folder and the home folder (a space in a user's name) keep the name alone.
    roots = {str(data_dir()): True, str(repo_root()): True}
    roots |= {tempfile.gettempdir(): False, str(Path.home()): False}
    for root in sorted(roots, key=len, reverse=True):
        for form in (root, root.replace("\\", "\\\\")):  # `repr` doubles the backslashes
            text = re.sub(
                re.escape(form) + _REST,
                lambda m, keep=roots[root]: _reduced(m.group(1), keep),
                text,
                flags=re.IGNORECASE,
            )

    def name(found: re.Match[str]) -> str:
        parts = [p for p in re.split(r"[\\/]+", found.group(0)) if p]
        return parts[-1] if parts else ""

    return _ABSOLUTE_PATH.sub(name, text)


def error_text(exc: BaseException) -> str:
    """F6 (R-07): the reason of an error as the learner may read it: for a file error, the
    system's reason and the file's name; else its message without paths (`without_paths`).
    PureWindowsPath splits on both separators: a Windows path loses its folders on Linux too."""
    if isinstance(exc, OSError) and exc.strerror:
        named = PureWindowsPath(str(exc.filename)).name if exc.filename else ""
        return f"{exc.strerror} ({named})" if named else exc.strerror
    return without_paths(str(exc))


def settings_path() -> Path:
    return data_dir() / "settings.json"


def api_keys_path() -> Path:
    """AD-20: `{slot: {host, key}}`, a slot being a model's id or, C1, `provider:<id>` for a
    key shared by a provider's models; read by `cloud_key` only, written by `write_api_key`
    and `delete_api_key` only."""
    return data_dir() / "api_keys.json"


PROVIDER_KEY_PREFIX = "provider:"
# C1: one writer at a time on `api_keys.json` (read, change, replace), whatever the thread.
_API_KEYS_LOCK = threading.Lock()


def provider_key_slot(provider_id: str) -> str:
    """C1: the `api_keys.json` slot of the key typed on a provider's card."""
    return f"{PROVIDER_KEY_PREFIX}{provider_id}"


def _api_keys() -> dict[str, Any]:
    try:
        keys = json.loads(
            _retry_locked(lambda: api_keys_path().read_text(encoding="utf-8"), _READ_RETRY_DELAYS)
        )
    except (OSError, ValueError):
        return {}
    return keys if isinstance(keys, dict) else {}


def _api_keys_to_update() -> dict[str, Any]:
    """The saved keys a writer starts from: `{}` only when the file is absent. An unreadable
    or invalid file raises OSError: rewriting it from scratch would erase every other key."""
    path = api_keys_path()
    try:
        keys = json.loads(
            _retry_locked(lambda: path.read_text(encoding="utf-8"), _READ_RETRY_DELAYS)
        )
    except FileNotFoundError:
        return {}
    except ValueError:
        keys = None
    if not isinstance(keys, dict):
        raise OSError(errno.EINVAL, f"{path.name} is not a valid JSON object: left untouched")
    return keys


def _key_slots(entry: CloudModel) -> list[tuple[str, Literal["provider", "file"]]]:
    """C1: where a key for `entry` may be saved, in reading order: its provider's slot (typed
    explicitly on the provider's card), then its own id (the former, per-model slot)."""
    slots: list[tuple[str, Literal["provider", "file"]]] = []
    if entry.provider_id:
        slots.append((provider_key_slot(entry.provider_id), "provider"))
    return [*slots, (entry.id, "file")]


def _saved_key(keys: dict[str, Any], slot: str, host: str) -> str | None:
    saved = keys.get(slot)
    if isinstance(saved, dict) and saved.get("host") == host and saved.get("key"):
        return str(saved["key"])
    return None


def _legacy_slots(
    provider_id: str, host: str, keys: dict[str, Any], cfg: Config | None
) -> list[str]:
    """C5a: the former per-model slots of `provider_id`'s declared models (enabled or not)
    holding a key for `host`, in declaration order. The configuration is read only when such
    a slot may exist (a saved key for `host` outside any provider's slot)."""
    candidates = {
        slot
        for slot in keys
        if not slot.startswith(PROVIDER_KEY_PREFIX) and _saved_key(keys, slot, host)
    }
    if not candidates:
        return []
    cfg = cfg or load_config()
    valid, disabled = cfg.cloud_models[0], cfg.cloud_models_disabled
    return [
        m.id for m in (*valid, *disabled) if m.provider_id == provider_id and m.id in candidates
    ]


def _file_key(
    entry: CloudModel, cfg: Config | None = None
) -> tuple[str, Literal["provider", "file"]] | None:
    keys = _api_keys()
    for slot, source in _key_slots(entry):
        key = _saved_key(keys, slot, entry.host)
        if key:
            return key, source
    if entry.provider_id:  # C5a: a key typed for a sibling model of the same provider and host
        for slot in _legacy_slots(entry.provider_id, entry.host, keys, cfg):
            key = _saved_key(keys, slot, entry.host)
            if key:
                return key, "file"
    return None


def _env_key(entry: CloudModel) -> str | None:
    if not entry.key_env:
        return None
    return os.environ.get(entry.key_env, "").strip() or None


def cloud_key(entry: CloudModel, cfg: Config | None = None) -> SecretStr | None:
    """The only reader of a key (AD-20): `api_keys.json` for this host first (C1: the
    provider's slot, then the model's own; C5a: then the former slots of its provider's other
    declared models), else the variable `key_env` names (blank counts as absent); `None` when
    none gives one. `cfg` (default: `load_config()`, read only when a sibling's key may
    exist) gives the declared models."""
    found = _file_key(entry, cfg)
    key = found[0] if found else _env_key(entry)
    return SecretStr(key) if key else None


def cloud_key_source(entry: CloudModel) -> Literal["provider", "file", "env"] | None:
    """Where `cloud_key` finds the key, for display only: never the key itself. C1:
    `provider` for the provider's slot, `file` for the model's own."""
    found = _file_key(entry)
    if found:
        return found[1]
    return "env" if _env_key(entry) else None


def api_key_host_changed(entry: CloudModel, cfg: Config | None = None) -> bool:
    """No usable saved key for this entry, but one was saved (in either slot, C1) for another
    host: it must be typed again."""
    if _file_key(entry, cfg):
        return False
    keys = _api_keys()
    return any(
        isinstance(saved, dict) and bool(saved.get("key")) and saved.get("host") != entry.host
        for saved in (keys.get(slot) for slot, _ in _key_slots(entry))
    )


def _provider_file_key(
    provider: CloudProvider, cfg: Config | None
) -> tuple[str, Literal["provider", "file"]] | None:
    keys = _api_keys()
    key = _saved_key(keys, provider_key_slot(provider.id), provider.host)
    if key:
        return key, "provider"
    for slot in _legacy_slots(provider.id, provider.host, keys, cfg):
        key = _saved_key(keys, slot, provider.host)
        if key:
            return key, "file"
    return None


def _provider_env_key(provider: CloudProvider) -> str | None:
    if not provider.key_env:
        return None
    return os.environ.get(provider.key_env, "").strip() or None


def provider_key(provider: CloudProvider, cfg: Config | None = None) -> SecretStr | None:
    """C5a (AD-20): a provider's key, for its model list and its card. In order: its slot
    `provider:<id>`, then the former slots of its declared models, each only when saved for
    the provider's host; else the variable `key_env` names. `cfg` (default: `load_config()`)
    gives the declared models."""
    found = _provider_file_key(provider, cfg)
    key = found[0] if found else _provider_env_key(provider)
    return SecretStr(key) if key else None


def provider_saved_key(provider: CloudProvider, cfg: Config | None = None) -> SecretStr | None:
    """S1: `provider_key` without the variable: the saved key alone, only when saved for the
    provider's host. For the decision API, which has its own fallbacks after it."""
    found = _provider_file_key(provider, cfg)
    return SecretStr(found[0]) if found else None


def provider_key_source(
    provider: CloudProvider, cfg: Config | None = None
) -> Literal["provider", "file", "env"] | None:
    """C5a: where `provider_key` finds the key (`provider`, `file` for a model's former slot,
    `env`), for display only: never the key itself."""
    found = _provider_file_key(provider, cfg)
    if found:
        return found[1]
    return "env" if _provider_env_key(provider) else None


def provider_key_host_changed(provider: CloudProvider, cfg: Config | None = None) -> bool:
    """C5a: no usable saved key for the provider, but one was saved (its slot or a declared
    model's) for another host: it must be typed again."""
    if _provider_file_key(provider, cfg):
        return False
    keys = _api_keys()
    cfg = cfg or load_config()
    valid, disabled = cfg.cloud_models[0], cfg.cloud_models_disabled
    slots = [provider_key_slot(provider.id)]
    slots += [m.id for m in (*valid, *disabled) if m.provider_id == provider.id]
    return any(
        isinstance(saved, dict) and bool(saved.get("key")) and saved.get("host") != provider.host
        for saved in (keys.get(slot) for slot in slots)
    )


def _replace_api_keys(keys: dict[str, Any]) -> None:
    _replace_file(api_keys_path(), json.dumps(keys, ensure_ascii=False, indent=2))


def write_api_key(slot: str, host: str, key: SecretStr) -> None:
    """The only writer of a key in `api_keys.json`: an atomic replace, under a lock (C1).
    `slot`: a model's id, or `provider_key_slot(id)`. Raises OSError on failure."""
    with _API_KEYS_LOCK:
        keys = _api_keys_to_update()
        keys[slot] = {"host": host, "key": key.get_secret_value()}
        _replace_api_keys(keys)


def delete_api_key(slot: str) -> bool:
    """C1: forget the key of `slot` (atomic replace, under the lock); `False` when there was
    none. Raises OSError on failure."""
    with _API_KEYS_LOCK:
        keys = _api_keys_to_update()
        if slot not in keys:
            return False
        del keys[slot]
        _replace_api_keys(keys)
        return True


def hf_token_path() -> Path:
    """Story 13 (CAP-5): the Hugging Face token Prompt Guard 2's download needs, outside the
    repository and erasable (delete the file), same shape and atomicity as `api_keys.json`
    (AD-20). Never read back by anything that traces or journals (AD-15: the download's
    `Authorization` header is masked before it reaches the journal, like any other secret
    header)."""
    return data_dir() / "hf_token.json"


def hf_token() -> SecretStr | None:
    """The file first, else `HF_TOKEN` (the variable `huggingface_hub` itself reads): `None`
    when neither gives one, which is what keeps the injection guardrail `not_installed`."""
    try:
        saved = json.loads(
            _retry_locked(lambda: hf_token_path().read_text(encoding="utf-8"), _READ_RETRY_DELAYS)
        )
        key = saved.get("key") if isinstance(saved, dict) else None
    except (OSError, ValueError):
        key = None
    key = (key or os.environ.get("HF_TOKEN", "")).strip()
    return SecretStr(key) if key else None


def write_hf_token(key: SecretStr) -> None:
    """The only writer of `hf_token.json`: an atomic replace. Raises OSError on failure."""
    _replace_file(hf_token_path(), json.dumps({"key": key.get_secret_value()}))


def rag_lab_dir() -> Path:
    """Story 30 (AD-20): the RAG workshop's vectors and indexes, built on demand, never in
    the repository; the folder can be deleted, HarnessLab stopped."""
    return data_dir() / "rag_lab"


LOCAL_OWNER = "local"  # Q1: the only learner of a workstation (lot I: the one connected)
_OWNER_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")
_DEVICE_NAME = re.compile(r"con|prn|aux|nul|(com|lpt)[0-9]")


def user_docs_dir(owner: str = LOCAL_OWNER) -> Path:
    """Q1 (AD-20): the learner's own documents, one folder per owner. `ValueError` when
    `owner` is not a plain lowercase name: it never leaves `user_docs/`, and two owners never
    share a folder where the system ignores case."""
    if not _OWNER_ID.fullmatch(owner) or _DEVICE_NAME.fullmatch(owner):
        raise ValueError("invalid owner id")
    return data_dir() / "user_docs" / owner


def memory_path() -> Path:
    """The global memory (AD-20), read and written by the session only (AD-23)."""
    return data_dir() / "memory.json"


def agent_cases_path() -> Path:
    """The session's agent cases (V1.5 CAP-3, D4): user data, never touched by the reset."""
    return data_dir() / "agent_cases.json"


def audit_path() -> Path:
    """The audit log H2 feeds, written by the session only (AD-20, AD-23)."""
    return data_dir() / "audit.log"
