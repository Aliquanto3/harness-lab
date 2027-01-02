"""J14 (lot J, AM-12b): the compression variants in the session, kept out of `app_session.py`
(`AppSession` inherits them). The choice and the cards' texts are `compression_choice`'s; the
compressors are `compression/surprisal.py` and `compression/abstractive.py`.

The mixin reads the session's own state (`_lock`, `_engine`, `_cloud`, `_active`, `_t`,
`_error`...): it is only ever used through `AppSession`.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from harness_lab import config
from harness_lab.compression.abstractive import AbstractiveCompressor
from harness_lab.compression.port import Compressor
from harness_lab.compression.surprisal import SurprisalCompressor
from harness_lab.context.segments import Part, SegmentKind
from harness_lab.messages import KeyedError, Message, missing_extra
from harness_lab.models.engine import CancelToken
from harness_lab.session import active_models, compression_choice
from harness_lab.session.refused import SendRefused
from harness_lab.trace.scope import current, scoped

# V6: under this room (or the text's own size, if smaller), a summary is not even asked.
MIN_SUMMARY_ROOM = 64


class CompressionVariants:
    def _compression_variant(self) -> str:
        """`active_models.compression` (a choice the file refused first), else `rules`."""
        return compression_choice.resolve(self.cfg, self._active_unsaved).active

    def _variant_title(self, variant: str) -> str:
        """The variant's name where it opens a sentence or a title (`names`: mid-sentence)."""
        return self._t(f"compression.variants.titles.{variant}")

    def _variant_name(self, variant: str) -> str:
        return self._t(f"compression.variants.names.{variant}")

    def _headroom_missing(self) -> Any:
        """Why Headroom cannot serve; only the `rules` variant needs it."""
        return self._compression_missing if self._compression_variant() == "rules" else None

    def variant_states(self) -> dict[str, compression_choice.Availability]:
        """J14: each variant against the model loaded now (greyed with its reason, or its
        cost): what the brick's card and the « Autres modèles » tab write."""
        with self._lock:
            engine, active, cloud = self._engine, self._active, self._cloud
        return {
            variant: compression_choice.availability(
                variant,
                loaded=engine is not None,
                active=active,
                cloud=cloud,
                can_measure=hasattr(engine, "window_surprisals"),
                rules_reason=self._compression_missing,
                chars_per_token=self.cfg.chars_per_token,
                lang=self._language,
                ratio=self._ratio,
            )
            for variant in compression_choice.VARIANTS
        }

    def price_changed(self, model_id: str) -> None:
        """S21: the active model's price changed: the « LLM » variant's cost is sent again."""
        with self._lock:
            active = self._cloud is not None and self._cloud.id == model_id
        if active:
            self._emit_bricks()

    def _variants_card(self) -> dict[str, Any]:
        """J14: the brick's card, « Variante » with one button per variant: the reason under
        a greyed one, its cost or where the text goes under an available one."""
        states = self.variant_states()
        choice = compression_choice.resolve(self.cfg, self._active_unsaved)
        shown = lambda m: m.render(self._language) if m is not None else None  # noqa: E731
        stale = None
        if choice.stale is not None:
            stale = self._t("compression.variants.stale", id=choice.stale)
        elif (reason := states[choice.active].reason) is not None and choice.active != "rules":
            stale = self._t("compression.variants.unusable_now", reason=shown(reason))
        # S13: « Installer » for Headroom while another variant serves (else on the brick).
        rules = None if choice.active == "rules" else missing_extra(states["rules"].reason)
        return {
            "install": self._install_offer(rules),
            "label_text": self._t("compression.variants.label"),
            "active": choice.active,
            "warning_text": stale,
            "compare": self._compare_card(),
            "options": [
                {
                    "id": variant,
                    "label_text": self._variant_name(variant),
                    "title_text": self._variant_title(variant),
                    "description_text": self._t(f"compression.variants.descriptions.{variant}"),
                    "available": state.available,
                    "reason_text": shown(state.reason),
                    "note_text": shown(state.note),
                }
                for variant, state in states.items()
            ],
        }

    def _compare_card(self) -> dict[str, Any]:
        """J16: the texts of the « Comparer » panel, and why it cannot open (no model loaded)."""
        with self._lock:
            loaded = self._engine is not None
        reason = None if loaded else Message("compression.variants.reasons.no_model")
        return {
            "label_text": self._t("compression.compare.label"),
            "title_text": self._t("compression.compare.title"),
            "running_text": self._t("compression.compare.running"),
            "close_text": self._t("compression.compare.close"),
            "confirm_text": self._t("compression.compare.confirm"),
            "reason_text": reason.render(self._language) if reason is not None else None,
        }

    def _select_compression(self, variant: str) -> Message:
        """J14 (class b): `variant` becomes the brick's compressor. `idle` only; a variant the
        loaded model cannot serve is refused with its reason (nothing written). The compressor
        is released and the brick loads the new one (no model to load: nothing more in memory)."""
        if variant not in compression_choice.VARIANTS:
            raise KeyError(variant)
        name, title = self._variant_name(variant), self._variant_title(variant)
        reason = self.variant_states()[variant].reason
        if reason is not None:
            raise SendRefused(reason)
        with self._lock:
            if self.state != "idle":
                raise SendRefused(self._refusal_reason())
            choice = compression_choice.resolve(self.cfg, self._active_unsaved)
            if choice.active == variant and choice.stale is None:
                return Message("other_models.active.already", model=title)
        failed = active_models.record("compression", variant, self._active_unsaved)
        if failed is not None:
            not_saved = Message("other_models.active.not_saved", model=title)
            self._error(Message("session.settings.unwritable"), failed, not_saved)
        self._release_compressor()
        self._request_compression_sync()
        self._emit_bricks()
        self._emit_architecture()
        key = "compression_applied" if failed is None else "not_saved"
        # « La variante « surprise » … » names it mid-sentence; « Surprise sert … » opens it.
        return Message(f"other_models.active.{key}", model=name if failed is None else title)

    def _surprisal_reason(self) -> Message | None:
        with self._lock:
            engine, active, cloud = self._engine, self._active, self._cloud
        return compression_choice.surprisal_reason(
            loaded=engine is not None,
            active=active,
            cloud=cloud,
            can_measure=hasattr(engine, "window_surprisals"),
        )

    def _variant_compressor(self, variant: str) -> Compressor:
        """The `surprisal` or `abstractive` compressor: no memory of its own (the loaded model
        reads, or rewrites), the engine asked for at each text."""
        label = self._compressor_label()
        if variant == "surprisal":
            return SurprisalCompressor(
                lambda: self._engine,
                label,
                unavailable=self._surprisal_reason,
                stopped=self._compression_stopped,
            )
        return AbstractiveCompressor(self._rewrite_text, label)

    def _compression_stopped(self) -> bool:
        """The step's stop (the turn's `CancelToken`), read between two windows of text."""
        cancel = self._compression_cancel
        return cancel is not None and cancel.cancelled

    @contextmanager
    def _engine_lent(self, compressor: Compressor) -> Iterator[None]:
        """A compressor that reads with the context's engine (`uses_engine`) takes its cache:
        the main context's state is copied before and put back after, as for a workshop's
        call (`_lab_restore`); a cloud model has no cache. The copy is the llama.cpp state of
        the conversation (its KV cache, AD-11's, as the sub-agent's and the workshops'): held
        for the step only, never counted in the memory budget. An engine without one (a
        server) has its context read again at the next call, said by `prefix_not_reused`."""
        lent = getattr(compressor, "uses_engine", False) and self._cloud is None
        saved = self._save_main_state() if lent else None
        try:
            yield
        finally:
            if lent:
                self._lab_restore(saved, "compression")

    def _rewrite_text(self, text: str) -> str:
        """The « résumé » call: `content/prompts/compression_summary.md` then `text`, no tools,
        no reasoning, the answer bounded to the text's own tokens (a longer one would be
        refused anyway), less when the window leaves less; the compaction's way (render, gauge,
        call), local or cloud (its cost counted by the call). Raises when the
        call gave no text: the compressor's caller keeps the original and says why (AD-16). A
        summary cut at its bound (`limit`) is refused too: a text cut short is not a summary. A stop
        gives the text back as it was (nothing to say). After a call that failed in this turn
        (its `harness_error` already traced), the next texts are not sent again."""
        turn = current().turn_id
        if turn is not None and self._rewrite_failed_turn == turn:
            raise traced(KeyedError("compression.variants.skipped"))
        if self._engine is None or self._caps is None or self._labels is None:
            raise KeyedError("compression.variants.reasons.no_model")
        prompt = config.content_file("prompts/compression_summary.md", self._language)
        owner = ("compression", "compression.compressor")
        bound = max(1, self._count_tokens(text.strip(), uncapped=True)[0])
        messages = [
            {
                "role": "system",
                "content": [
                    Part(
                        SegmentKind.SYSTEM_PROMPT,
                        prompt.read_text(encoding="utf-8").strip(),
                        *owner,
                    )
                ],
            },
            {"role": "user", "content": [Part(SegmentKind.HISTORY, text, *owner)]},
        ]
        self._rewrites += 1
        call_id = f"{current().step_id}.r{self._rewrites}"
        with scoped(call_id=call_id):
            rendered, payload = self._render_summary(messages, call_id, bound)
            if payload["overflow"]:
                # The text's own size does not fit beside it: what the window leaves.
                room = self._window - (getattr(rendered, "raw_total", None) or payload["used"])
                if room >= min(bound, MIN_SUMMARY_ROOM):
                    bound = min(bound, room)
                    rendered, payload = self._render_summary(messages, call_id, bound)
            if payload["overflow"]:
                raise KeyedError("compression.variants.too_long")
            self._journal().emit("context_rendered", payload)
            out = self._call_model(
                rendered,
                self._compression_cancel or CancelToken(),
                (),
                bound,
                error_effect=Message("session.compression.failed.effect"),
            )
        answer = (out.text or "").strip()
        if out.status == "cancelled":
            return text
        if out.status == "limit":
            raise KeyedError("compression.variants.cut", tokens=bound)
        if out.status != "completed" or not answer:
            error = KeyedError("compression.variants.call_failed", status=out.status)
            if out.status == "error":  # the call's own `harness_error` is in the trace
                self._rewrite_failed_turn = turn
                raise traced(error)
            raise error
        return answer


def traced(error: KeyedError) -> KeyedError:
    """`error` whose `harness_error` is already in the trace: the step writes its reason on
    the text only (one `harness_error` per failure)."""
    error.traced = True  # type: ignore[attr-defined]
    return error
