"""J16 (lot J, AM-12d): the « Comparer » view of the Compression card. The same text goes
through each variant (rules, surprise, summary) and the answer lines the results up: the text
obtained, the tokens before and after, the rate, the time, the memory added.

Nothing here chooses a variant: the brick's own compressor (`self._compressor`) and
`active_models.compression` are never touched. The variants are J14's (`compression_choice`
for their availability and cost, `compression_variants` for the compressors and the engine
lent to them); this mixin only runs them side by side. It reads the session's own state
(`_lock`, `_engine`, `_cloud`...): it is only ever used through `AppSession`.
"""

from __future__ import annotations

import hashlib
import time
from typing import Any

from harness_lab import config
from harness_lab.compression.port import Compressor
from harness_lab.messages import Message, number, render, sentence
from harness_lab.models.engine import CancelToken
from harness_lab.models.load_registry import COMPRESSOR, process_rss
from harness_lab.session import compression_choice
from harness_lab.session.refused import SendRefused
from harness_lab.trace.scope import scoped

COMPONENT = "compression.compressor"


class CompressionCompare:
    def _compare_text(self) -> tuple[str, str, str]:
        """`(kind, source_text, text)`: the last text the compression step saw (a tool result
        or a RAG excerpt), else the example of `content/compression.yaml`."""
        content = self._compression_content
        assert content is not None
        if self._compare_source is not None:
            source, text = self._compare_source
            return "tool", source, text.strip()
        return "example", "", content.compare_example_text.strip()

    def compression_compare(
        self,
        only: tuple[str, ...] | None = None,
        confirm_cloud: bool = False,
        text_id: str | None = None,
    ) -> dict[str, Any]:
        """Intention `compression_compare` (class b): `idle` only, a model loaded. The session
        is in `llm_lab` while the variants run, one after the other, and goes back to `idle`
        at the end (« Arrêter » is heard between two variants). `only`: the variants to run
        (all three when absent). A cloud variant runs only with `confirm_cloud`, after the
        notice (what leaves, what it costs) the first answer carried: without it, its column
        is that notice and nothing is sent. The agreement is bound to the text the notice
        spoke of: `text_id` is the answer's own; a text changed since (a turn in between), or
        no `text_id`, and the column is the notice again, for the new text."""
        if self._compression_content is None:
            raise SendRefused(Message("compression.compare.no_content"))
        with self._memory_lock, self._lock:
            kept = self._lab_top  # the « LLM nu » screen's last distribution is not ours to erase
            request_id, cancel, _ = self._lab_begin(False, False)
            self._lab_top = kept
        try:
            self._emit_state()
            return self._compare_run(request_id, cancel, only, confirm_cloud, text_id)
        finally:
            self._lab_release(request_id)

    def _compare_run(
        self,
        request_id: str,
        cancel: CancelToken,
        only: tuple[str, ...] | None,
        confirm: bool,
        text_id: str | None,
    ) -> dict[str, Any]:
        lang = self._language
        kind, source, text = self._compare_text()
        shown_id = compare_text_id(text)
        confirm = confirm and text_id == shown_id
        active = self._compression_variant()
        states = self.variant_states()
        before, estimated = self._count_tokens(text)
        columns: list[dict[str, Any]] = []
        for variant in compression_choice.VARIANTS:
            if only is not None and variant not in only:
                continue
            state = states[variant]
            column: dict[str, Any] = {
                "id": variant,
                "label_text": self._variant_title(variant),
                "active": variant == active,
                "state": "done",
                "reason_text": None,
                "notice_text": None,
                "text": None,
                "rows": [],
            }
            if state.reason is not None:
                column |= {"state": "unavailable", "reason_text": state.reason.render(lang)}
            elif cancel.cancelled:
                column |= {"state": "error", "reason_text": self._t("compression.compare.stopped")}
            elif state.cloud and not confirm:
                column |= {"state": "confirm", "notice_text": self._compare_notice(len(text))}
            else:
                column |= self._compare_one(request_id, variant, text, before, estimated, cancel)
            columns.append(column)
        chars = self._n(len(text))
        if kind == "tool":
            source_text = self._t("compression.compare.source_tool", source=source, chars=chars)
        else:
            source_text = self._t("compression.compare.source_example", chars=chars)
        return {
            "source_kind": kind,
            "source_text": source_text,
            "chars": len(text),
            "text_id": shown_id,
            "active_text": self._t("compression.compare.active", name=self._variant_name(active)),
            "columns": columns,
        }

    def _compare_notice(self, chars: int) -> str:
        """What leaves for the cloud provider and what it costs, said before anything is sent."""
        cloud = self._cloud
        assert cloud is not None
        where = {"provider": cloud.provider, "hosting": cloud.hosting_text, "chars": self._n(chars)}
        usd = compression_choice.estimate_usd(cloud, chars, self.cfg.chars_per_token, self._ratio)
        if usd is None:
            return self._t("compression.compare.cloud_notice_unpriced", **where)
        cost = compression_choice.cost_text(usd, self._language)
        return self._t("compression.compare.cloud_notice", **where, cost=cost)

    def _compare_compressor(self, variant: str) -> tuple[Compressor, bool]:
        """`(compressor, temporary)`. The rules: the brick's Headroom when it is the loaded
        compressor, else one loaded for the comparison (its budget checked first) and closed
        after. The others hold no model of their own (J14)."""
        if variant != "rules":
            return self._variant_compressor(variant), False
        with self._lock:
            loaded, loading = self._compressor, self._compression_loading
        if loading:  # the card is loading Headroom: no second one beside it
            raise SendRefused(
                self._compression_unavailable() or Message("session.compression.loading")
            )
        if loaded is not None and self._compression_variant() == "rules":
            return loaded, False
        cost = 0 if self._compressor_imported else self.cfg.compression_cost_bytes
        label = self._compressor_label(to_load=True)
        refusal = self._load_registry.check_component(label, cost, COMPRESSOR) if cost else None
        if refusal is not None:
            raise SendRefused(refusal)
        compressor = self._compressor_factory()
        self._compressor_imported = True
        return compressor, True

    def _compare_one(
        self,
        request_id: str,
        variant: str,
        text: str,
        before: int,
        estimated: bool,
        cancel: CancelToken,
    ) -> dict[str, Any]:
        """One column: `text` through `variant`. A failure is the column's reason (AD-16) and
        the text stays as it was; a stop is said as such. A cloud call's cost is already in the
        session's total (`run_call` records it, even when stopped or failed after the call):
        `_turn_costs` is only read here, for the column's « Coût réel »."""
        lang = self._language
        scope = self._lab_scope(request_id) | {
            "step_id": f"{request_id}.{variant}",
            "brick": "compression",
            "component": COMPONENT,
        }
        costs_from = len(self._turn_costs)
        compressor: Compressor | None = None
        temporary = False
        previous_cancel, self._compression_cancel = self._compression_cancel, cancel
        try:
            with scoped(**scope):
                rss = process_rss()
                started = time.monotonic()
                compressor, temporary = self._compare_compressor(variant)
                with self._engine_lent(compressor):
                    result = compressor.compress(text)
                seconds = time.monotonic() - started
                added = max(0, process_rss() - rss)
            obtained = (result.text or "").strip()
            if cancel.cancelled:
                return {"state": "error", "reason_text": self._t("compression.compare.stopped")}
            if not obtained:  # nothing back is no « 100 % de moins »
                return {"state": "error", "reason_text": self._t("compression.compare.empty")}
            after, after_estimated = self._count_tokens(obtained)
            costs = self._turn_costs[costs_from:]
            spent = sum(c.input_usd + c.output_usd for c in costs) if costs else None
            rows = self._compare_rows(
                before, after, estimated or after_estimated, seconds, added, spent
            )
            return {"text": obtained, "rows": rows}
        except Exception as exc:  # noqa: BLE001 - AD-16: a failed variant is a column, not a crash
            if isinstance(exc, SendRefused):
                reason = render(exc.reason_text, lang)
            else:
                key = "compression.compare.failed"
                cause = sentence(exc)
                if not render(cause, lang):
                    key, cause = f"{key}_unknown", ""
                reason = render(Message(key, cause=cause), lang)
            return {"state": "error", "reason_text": reason}
        finally:
            self._compression_cancel = previous_cancel
            del self._turn_costs[costs_from:]
            if temporary and compressor is not None:
                try:
                    compressor.close()
                except Exception:  # noqa: BLE001, S110 - AD-16: closing is best effort
                    pass

    def _compare_rows(
        self,
        before: int,
        after: int,
        estimated: bool,
        seconds: float,
        added: int,
        cost_usd: float | None,
    ) -> list[dict[str, str]]:
        lang = self._language
        mark = "≈ " if estimated else ""
        percent = round((before - after) * 100 / before) if before else 0
        if after < before and percent > 0:
            figure = f"{number(percent, lang)} %" if lang != "en" else f"{percent}%"
            ratio = self._t("compression.compare.ratio_value", percent=figure)
        else:
            ratio = self._t("compression.compare.ratio_none")
        tokens = self._t(
            "compression.compare.tokens_value",
            before=f"{mark}{self._n(before)}",
            after=f"{mark}{self._n(after)}",
        )
        rows = [
            ("tokens", tokens),
            ("ratio", ratio),
            ("duration", f"{self._decimal(f'{seconds:.2f}')} s"),
            ("ram", config.size_fr(added, lang)),
        ]
        if cost_usd is not None:
            rows.append(("cost", compression_choice.cost_text(cost_usd, lang)))
        return [
            {"label_text": self._t(f"compression.compare.rows.{key}"), "value_text": value}
            for key, value in rows
        ]


def compare_text_id(text: str) -> str:
    """The compared text's fingerprint: what a cloud agreement is bound to."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
