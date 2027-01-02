"""J9 (AD-40): what a cloud embedding changes for the session's RAG brick, a mixin of
`AppSession`.

The search stops, with its reason, when the key is missing or refused, or the spending cap is
reached: a state of the brick, read at each availability check, so it ends by itself when its
cause does, the index untouched. An outage (network, quota, 5xx) fails one turn's search and the
next question tries again. No path here leads back to a local embedding.
"""

from __future__ import annotations

from typing import Any

from pydantic import SecretStr

from harness_lab import config
from harness_lab.cloud import embedding_warning
from harness_lab.config import CloudEmbedding
from harness_lab.messages import KeyedError, Lazy, Message, sentence
from harness_lab.models.cloud_base import ProviderError, session_cap_error
from harness_lab.models.cloud_embedding import CloudEmbedder, key_refusal
from harness_lab.models.engine import CancelToken
from harness_lab.rag import index as rag_index
from harness_lab.rag import outbound
from harness_lab.rag.corpus import chunk_corpus


class CloudRag:
    def _init_cloud_rag(self: Any) -> None:
        self._cloud_embedding_transport: Any = None  # tests: an `httpx.MockTransport`
        self._rag_blocked: str | None = None  # the chosen cloud embedding left out, and why
        # What was confirmed, this session only: (embedding, language, digest of what leaves).
        self._rag_acknowledged: set[tuple[str, str, str]] = set()
        self._rag_refused: tuple[SecretStr, Any] | None = None  # the key refused, and the reason
        self._rag_outage: Any = None  # why the last call failed, until one succeeds
        self._rag_stop_shown = False  # whether the card last said the search is stopped
        self._rag_excluded = 0  # documents the index leaves out

    def _cloud_embedder(
        self: Any, model: CloudEmbedding, cancel: CancelToken | None = None
    ) -> CloudEmbedder:
        return CloudEmbedder(
            model,
            self.cfg,
            transport=self._cloud_embedding_transport,
            cancel=cancel,
            lang=lambda: self._language,
        )

    def _rag_cloud_stop(self: Any) -> Any:
        """Why the active cloud embedding can serve no search now, bare; `None` when it can, or
        with a local one."""
        if self._rag_blocked is not None:
            return self._rag_blocked
        model = self._rag_model
        if not isinstance(model, CloudEmbedding):
            return None
        missing = key_refusal(model, self.cfg)
        if missing is not None:
            return missing
        refused = self._rag_refused
        if refused is not None and refused[0] == config.provider_key(model.source, self.cfg):
            return refused[1]
        capped = session_cap_error(model, self.cfg.max_session_usd)
        return None if capped is None else capped.message_text

    def _rag_cloud_reason(self: Any) -> Message | None:
        stop = self._rag_cloud_stop()
        return None if stop is None else Message("session.rag.cloud.unavailable", reason=stop)

    def _rag_cloud_failed(self: Any, model: CloudEmbedding, exc: BaseException) -> Message:
        """A failed call kept for the card, and the text of the step that made it. What
        `_rag_cloud_stop` reads afresh (no key, the cap) is not kept."""
        reason: Any = Lazy(lambda lang: rag_index.exception_text(exc, lang))
        if isinstance(exc, KeyedError):
            reason = exc.message
        if isinstance(exc, ProviderError) and exc.http_status in (401, 403):
            key = config.provider_key(model.source, self.cfg)
            if key is not None:
                self._rag_refused = (key, reason)
        elif isinstance(exc, KeyedError) and self._rag_cloud_stop() is None:
            self._rag_outage = reason
        return Message("session.rag.cloud.search_failed", reason=sentence(reason))

    def _rag_cloud_forget(self: Any) -> None:
        self._rag_refused = self._rag_outage = None

    def embedding_key_changed(self: Any) -> None:
        """A key was saved: one refused before gets a new chance, even typed again the same (a
        plan enabled since), and the cards say what the brick can do now."""
        self._rag_cloud_forget()
        if isinstance(self._rag_model, CloudEmbedding):
            self._emit_bricks()
            self._emit_architecture()

    def _rag_cloud_catch_up(self: Any) -> None:
        """At each turn: a key gone or the cap reached since the card was drawn is said there."""
        if (self._rag_cloud_stop() is not None) != self._rag_stop_shown:
            self._emit_bricks()

    def _rag_read_excluded(self: Any, model: Any) -> None:
        """After `_rag_refresh`: how many documents the index in service leaves out."""
        self._rag_excluded = 0
        if isinstance(model, CloudEmbedding) and self._rag_index_kind is None:
            try:
                meta = rag_index.read_meta(self._rag_index_path())
                self._rag_excluded = meta.excluded_documents
            except Exception:  # noqa: BLE001 - replaced since it was read: no figure
                pass

    def _rag_cloud_notes(self: Any) -> list[str]:
        """The drawer's lines: what leaves at each turn, the documents not indexed, the last
        outage."""
        self._rag_stop_shown = self._rag_cloud_stop() is not None
        model = self._rag_model
        if not isinstance(model, CloudEmbedding):
            return []
        notes = [Message("session.rag.cloud.sends", model=model.model, provider=model.provider)]
        if self._rag_excluded:
            notes.append(Message("session.rag.cloud.excluded", count=self._rag_excluded))
        if self._rag_outage is not None and self._rag_cloud_stop() is None:
            notes.append(Message("session.rag.cloud.outage", reason=sentence(self._rag_outage)))
        return [self._text(note) for note in notes]

    def _rag_consent(self: Any, model: CloudEmbedding) -> tuple[str, str, str]:
        """What a confirmation covers: a corpus edited since, or another language, asks again."""
        content, sent = self._rag_content, []
        if content is not None:
            chunks = chunk_corpus(content, self.cfg.rag_chunk_max_chars, self._language)
            sent = outbound.indexed(content, chunks, model)[0]
        return model.id, self._language, rag_index.corpus_digest(sent)

    def _rag_confirmed(self: Any, model: CloudEmbedding) -> bool:
        return self._rag_consent(model) in self._rag_acknowledged

    def _rag_build_warning(self: Any, model: Any) -> dict[str, Any] | None:
        """The warning to confirm before the corpus leaves: `None` for a local embedding, or
        once confirmed in this session."""
        if not isinstance(model, CloudEmbedding) or self._rag_confirmed(model):
            return None
        return embedding_warning(model, self._language, build=True)
