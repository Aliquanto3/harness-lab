"""The cloud adapter of the embedding port (J9, AD-40): `POST <base_url>/embeddings`, the
OpenAI dialect, for the RAG brick only.

Same contract as `LlamaCppEmbedder`: normalized vectors, `max_tokens`, `last_truncated`. The key
is read before each batch (`config.provider_key`), so one removed or entered during the session
counts at once; the session's cap is checked before each batch and its cost joins the session's
only counter (`record_spend`). Nothing here ever falls back to a local model: whatever prevents
a call is raised, with its reason. Requests go through `net` (AD-15), which traces the exact
body and masks the key.
"""

from __future__ import annotations

import json
import math
import time
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any

import httpx
from pydantic import SecretStr

from harness_lab import config, greenops
from harness_lab.config import CloudEmbedding, estimate_tokens
from harness_lab.greenops import Impact
from harness_lab.messages import Message
from harness_lab.models.cloud_base import (
    CallCost,
    ChatBody,
    ChatEnd,
    CloudEngine,
    pace,
    record_spend,
    session_cap_error,
)
from harness_lab.models.embedding import EmbedderRefused, normalize
from harness_lab.models.engine import CancelToken
from harness_lab.rag.corpus import Chunk
from harness_lab.rag.index import passage_text
from harness_lab.trace.journal import get_journal
from harness_lab.trace.scope import current, scoped

# A text is cut at `max_tokens` × this many characters: about half of what European text needs
# per token, so what is sent stays under the provider's limit without its tokenizer.
CUT_CHARS_PER_TOKEN = 2


def key_refusal(entry: CloudEmbedding, cfg: config.Config) -> Message | None:
    """Why no key can go out for `entry` (none, or one saved for another host), or `None`."""
    if config.provider_key(entry.source, cfg) is not None:
        return None
    changed = config.provider_key_host_changed(entry.source, cfg)
    key = "cloud_key_host_changed" if changed else "cloud_key_missing"
    return Message(f"models.embedding.{key}", provider=entry.provider)


class _Call(CloudEngine):
    """One request: the headers, the refusals and the network errors of every cloud adapter."""

    api = "openai_embeddings"
    endpoint = "/embeddings"

    def _read(
        self, response: httpx.Response, cancel: CancelToken
    ) -> Iterator[tuple[str, str] | ChatEnd]:
        response.read()
        yield "body", response.text


def cut_inputs(entry: CloudEmbedding, texts: Sequence[str], prefix: str) -> list[str]:
    """The strings of `texts` as they leave: prefixed, then cut to the entry's limit."""
    limit = entry.max_tokens * CUT_CHARS_PER_TOKEN
    return [(prefix + text)[:limit] for text in texts]


@dataclass(frozen=True)
class CorpusFigures:
    """J10: what indexing excerpts at a provider sends and what it would cost, estimated."""

    excerpts: int
    size_bytes: int
    usd: float
    eur: float
    eur_per_usd: float
    rate_checked: date | None
    price_checked: date


def corpus_figures(
    entry: CloudEmbedding, chunks: Sequence[Chunk], cfg: config.Config
) -> CorpusFigures:
    """The figures of `chunks`, which are those that may leave (`outbound.indexed`). The tokens
    are estimated as for an answer without `usage` (`chars_per_token`)."""
    sent = cut_inputs(entry, [passage_text(chunk) for chunk in chunks], entry.passage_prefix)
    tokens = sum(estimate_tokens(text, cfg.chars_per_token) for text in sent)
    usd = tokens * entry.pricing.input_usd_per_mtok / 1_000_000
    return CorpusFigures(
        excerpts=len(sent),
        size_bytes=sum(len(text.encode("utf-8")) for text in sent),
        usd=usd,
        eur=usd * cfg.eur_per_usd,
        eur_per_usd=cfg.eur_per_usd,
        rate_checked=cfg.eur_per_usd_checked,
        price_checked=entry.pricing.checked,
    )


class CloudEmbedder:
    """An `Embedder` whose vectors come from a provider."""

    def __init__(
        self,
        entry: CloudEmbedding,
        cfg: config.Config,
        *,
        transport: httpx.BaseTransport | None = None,
        cancel: CancelToken | None = None,
        lang: Callable[[], str] = lambda: config.DEFAULT_LANGUAGE,
    ) -> None:
        self.entry = entry
        self.model_id = entry.id
        self.dims = entry.dims
        self.max_tokens = entry.max_tokens
        self.provider_id = entry.provider_id  # `outbound.indexed`: what may leave is filtered
        self.declaration = entry.declaration  # kept in the index it builds
        self.batch_max_inputs = entry.batch_max_inputs
        self.last_truncated: int | None = None
        self.spent_usd = 0.0  # by this embedder, for the build's cost record
        self._cfg = cfg
        self._cancel = cancel or CancelToken()
        self._lang = lang
        self._call = _Call(
            entry,
            SecretStr(""),
            transport=transport,
            connect_timeout_s=cfg.cloud_connect_timeout_s,
            read_timeout_s=cfg.cloud_read_timeout_s,
        )

    def embed_queries(self, texts: Sequence[str]) -> list[list[float]]:
        return self._embed(texts, self.entry.query_prefix)

    def embed_passages(self, texts: Sequence[str]) -> list[list[float]]:
        return self._embed(texts, self.entry.passage_prefix)

    def use_cancel(self, cancel: CancelToken) -> None:
        """The turn's token, so that « Arrêter » also ends the wait before its question leaves."""
        self._cancel = cancel

    def close(self) -> None:
        self._call.close()

    def _embed(self, texts: Sequence[str], prefix: str) -> list[list[float]]:
        limit = self.max_tokens * CUT_CHARS_PER_TOKEN
        self.last_truncated = sum(len(prefix + text) > limit for text in texts)
        full = cut_inputs(self.entry, texts, prefix)
        vectors: list[list[float]] = []
        for start in range(0, len(full), self.batch_max_inputs):
            vectors += self._batch(full[start : start + self.batch_max_inputs])
        return vectors

    def _check(self) -> None:
        """The key of the moment taken, or the reason nothing may leave now."""
        key = config.provider_key(self.entry.source, self._cfg)
        if key is None:
            raise EmbedderRefused(
                key_refusal(self.entry, self._cfg)
                or Message("models.embedding.cloud_key_missing", provider=self.entry.provider)
            )
        refused = session_cap_error(self.entry, self._cfg.max_session_usd)
        if refused is not None:
            raise refused
        self._call.use_key(key)

    def _batch(self, texts: list[str]) -> list[list[float]]:
        self._check()  # a refused call must not take the spacing's slot
        if self._cancel.cancelled or not pace(self.entry, self._cancel):
            raise EmbedderRefused("models.embedding.cloud_cancelled")
        self._check()  # again: either may have changed during the wait
        body = {"model": self.entry.model, "input": texts, "encoding_format": "float"}
        sent = ChatBody(json.dumps(body, ensure_ascii=False).encode("utf-8"))
        started = time.monotonic()
        with scoped(origin="model", brick="rag", component="rag.retriever"):
            parts = list(self._call.complete(sent, self._cancel))
        answer = parts[0]
        if isinstance(answer, ChatEnd):  # `tool_use_failed`, which no embedding endpoint sends
            raise self._incomplete()
        try:
            data = json.loads(answer[1])
        except ValueError:
            data = None
        # An answer is billed even when its vectors cannot be used.
        self._record(data, texts, round((time.monotonic() - started) * 1000))
        return self._vectors(data, len(texts))

    def _incomplete(self) -> EmbedderRefused:
        return EmbedderRefused("models.embedding.cloud_incomplete", provider=self.entry.provider)

    def _record(self, data: Any, texts: list[str], duration_ms: int) -> None:
        usage = data.get("usage") if isinstance(data, dict) else None
        tokens = usage.get("prompt_tokens") if isinstance(usage, dict) else None
        source = "api"
        if not isinstance(tokens, int) or isinstance(tokens, bool) or tokens <= 0:
            source = "estimate"
            tokens = sum(estimate_tokens(text, self._cfg.chars_per_token) for text in texts)
        usd = tokens * self.entry.pricing.input_usd_per_mtok / 1_000_000
        self.spent_usd += usd
        journal = get_journal()
        record_spend(
            CallCost(usd, 0.0, source),
            self._cfg.eur_per_usd,
            lambda spend: journal.emit("consumption_updated", spend),
            # U5: counted as not measured, never as 0.
            impact=Impact(
                greenops.ECOLOGITS,
                Message("greenops.cloud.not_matched", model=self.entry.model),
            ),
            in_conversation=current().turn_id is not None,
            hosting="network",
            duration_ms=duration_ms,
            lang=self._lang(),
        )

    def _vectors(self, data: Any, count: int) -> list[list[float]]:
        rows = data.get("data") if isinstance(data, dict) else None
        if not isinstance(rows, list) or len(rows) != count:
            raise self._incomplete()
        vectors: list[Any] = [None] * count
        for rank, row in enumerate(rows):
            at = row.get("index", rank) if isinstance(row, dict) else None
            vector = row.get("embedding") if isinstance(row, dict) else None
            numbers = isinstance(vector, list) and all(
                isinstance(x, int | float) and not isinstance(x, bool) and math.isfinite(x)
                for x in vector
            )
            # A place out of range or taken twice would give a text another one's vector.
            if not isinstance(at, int) or not 0 <= at < count or vectors[at] is not None:
                raise self._incomplete()
            if not numbers or not vector:
                raise self._incomplete()
            if len(vector) != self.dims:
                raise EmbedderRefused(
                    "models.embedding.cloud_wrong_dims",
                    model=self.model_id,
                    found=len(vector),
                    declared=self.dims,
                )
            vectors[at] = normalize(vector)
        return vectors
