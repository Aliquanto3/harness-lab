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
from harness_lab.config import CloudEmbedding
from harness_lab.messages import KeyedError, Lazy, Message, sentence
from harness_lab.models.cloud_base import ProviderError, session_cap_error
from harness_lab.models.cloud_embedding import CloudEmbedder, corpus_figures, key_refusal
from harness_lab.models.engine import CancelToken
from harness_lab.rag import index as rag_index
from harness_lab.rag import outbound
from harness_lab.rag.corpus import chunk_corpus
from harness_lab.session import active_models
from harness_lab.session.compression_choice import cost_text


def _told_apart(cost: float, left: float, lang: str) -> tuple[str, str]:
    """A cost and the smaller amount left, with the decimals it takes for the two to differ."""
    texts = cost_text(cost, lang), cost_text(left, lang)
    for extra in range(1, 20):
        if texts[0] != texts[1]:
            break
        texts = cost_text(cost, lang, extra), cost_text(left, lang, extra)
    return texts


class CloudRag:
    def _init_cloud_rag(self: Any) -> None:
        self._cloud_embedding_transport: Any = None  # tests: an `httpx.MockTransport`
        self._rag_blocked: str | None = None  # the chosen cloud embedding left out, and why
        self._rag_refused: tuple[SecretStr, Any] | None = None  # the key refused, and the reason
        self._rag_outage: Any = None  # why the last call failed, until one succeeds
        self._rag_stop_shown = False  # whether the card last said the search is stopped
        self._rag_excluded = 0  # documents the index leaves out
        self._rag_lost_usd = 0.0  # billed by the builds that wrote no index, until one does
        # J10: the `consent_id` of the warnings confirmed since the launch, each with its
        # model's id. In memory only: never written, neither « Réinitialiser » nor « Annuler »
        # touches it, and a restart asks again. Read and written under `self._lock`.
        self._rag_consents: dict[str, str] = {}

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
            return Message("session.rag.cloud.blocked", reason=self._rag_blocked)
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
        outage, what an unfinished build cost."""
        self._rag_stop_shown = self._rag_cloud_stop() is not None
        model = self._rag_model
        if not isinstance(model, CloudEmbedding):
            return []
        notes = [Message("session.rag.cloud.sends", model=model.model, provider=model.provider)]
        if self._rag_excluded:
            notes.append(Message("session.rag.cloud.excluded", count=self._rag_excluded))
        if self._rag_outage is not None and self._rag_cloud_stop() is None:
            notes.append(Message("session.rag.cloud.outage", reason=sentence(self._rag_outage)))
        if (lost := self._rag_lost_usd) > 0:
            cost = Lazy(lambda lang: cost_text(lost, lang))
            notes.append(
                Message("session.rag.cloud.build_lost", cost=cost, provider=model.provider)
            )
        return [self._text(note) for note in notes]

    def _rag_sent_chunks(self: Any, model: CloudEmbedding) -> list[Any] | None:
        """The excerpts a build would send `model`'s provider now; `None` without a corpus."""
        content = self._rag_content
        if content is None:
            return None
        chunks = chunk_corpus(content, self.cfg.rag_chunk_max_chars, self._language)
        return outbound.indexed(content, chunks, model)[0]

    def _rag_consent(self: Any, model: CloudEmbedding) -> str | None:
        """What the warning shows now (`active_models.consent_id`); `None` without a corpus."""
        chunks = self._rag_sent_chunks(model)
        if chunks is None:
            return None
        figures = corpus_figures(model, chunks, self.cfg)
        return active_models.consent_id(model, self._language, chunks, figures)

    def _rag_consent_refusal(
        self: Any, model: CloudEmbedding, acknowledged: bool, consent_id: str | None
    ) -> Message | None:
        """Nothing leaves before the warning is confirmed, for what it showed: another model,
        language or corpus since then asks again. A page that sends no confirmation for a
        model already accepted was drawn before that change: said as such."""
        if not acknowledged:
            with self._lock:
                changed = model.id in self._rag_consents.values()
            return Message(f"other_models.cloud.{'changed' if changed else 'unacknowledged'}")
        if consent_id is None or consent_id != self._rag_consent(model):
            return Message("other_models.cloud.changed")
        return None

    def _rag_confirmation_needed(self: Any, model: CloudEmbedding) -> bool:
        """Whether `model` is confirmed before it is chosen or built: the one place that says
        how often. J10: once a session for what the warning shows (`consent_id`)."""
        consent = self._rag_consent(model)
        with self._lock:
            return consent not in self._rag_consents

    def _rag_accept(
        self: Any, model: CloudEmbedding, acknowledged: bool, consent_id: str | None
    ) -> None:
        """J10: keeps a confirmation, only of what the learner's warning showed."""
        if acknowledged and consent_id is not None and consent_id == self._rag_consent(model):
            with self._lock:
                self._rag_consents[consent_id] = model.id

    def _rag_cap_refusal(self: Any, model: CloudEmbedding) -> Message | None:
        """J10: an indexing estimated above what is left of the session's cap is not started."""
        chunks = self._rag_sent_chunks(model)
        if chunks is None:
            return None
        usd = corpus_figures(model, chunks, self.cfg).usd
        cap = self.cfg.max_session_usd
        left = max(cap - self._finops_spent(), 0.0)
        if usd <= left:
            return None
        return Message(
            "other_models.cloud.over_cap",
            cost=Lazy(lambda lang: _told_apart(usd, left, lang)[0]),
            left=Lazy(lambda lang: _told_apart(usd, left, lang)[1]),
            cap=Lazy(lambda lang: cost_text(cap, lang)),
        )

    def _rag_build_refusal(
        self: Any, model: CloudEmbedding, acknowledged: bool, consent_id: str | None
    ) -> Message | None:
        """Why a build may not send the corpus to `model`'s provider now. First what would stop
        every batch (no key, the cap reached, even at a price of 0)."""
        if (stopped := self._rag_cloud_reason()) is not None:
            return stopped
        if self._rag_confirmation_needed(model):
            unconfirmed = self._rag_consent_refusal(model, acknowledged, consent_id)
            if unconfirmed is not None:
                return unconfirmed
        return self._rag_cap_refusal(model)

    def _rag_build_warning(self: Any, model: Any) -> dict[str, Any] | None:
        """The warning to confirm before a build sends the corpus; `None` for a local one."""
        if not isinstance(model, CloudEmbedding) or not self._rag_confirmation_needed(model):
            return None
        chunks = self._rag_sent_chunks(model)
        if chunks is None:
            return None
        return active_models.corpus_warning(model, self.cfg, self._language, chunks, build=True)
