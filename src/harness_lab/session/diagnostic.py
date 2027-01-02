"""Minimal diagnostic session (AD-3).

Before a model is confirmed usable, HarnessLab has exactly one session state:
`diagnostic`. It only handles the `select_model` intention. Later stories add
the other states (`idle`, `turn`, ...); this module is not to be pre-built
for them.

Startup rule (story 1b): the saved `selected_model` if still usable; else the
only usable file; with several, the default model file (`config.DEFAULT_MODEL_FILE`, by file
name, not saved as a choice) when it is one of them; else block until the user picks one. A
model served by an already-running local server (story 18) is taken back when it was the saved
choice and is still served, but never chosen by default: served models only block
until the user picks one. Once a model is handed out for loading, a new choice is a
hot switch (story 17, CAP-34): the application session loads it, and saves it after
a success.
"""

from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
from pydantic import SecretStr

from harness_lab import config
from harness_lab.cloud import (
    CloudContent,
    chat_fields,
    disclosure,
    fill,
    load_cloud_content,
    policy_rows,
    price_line_fr,
    stale_price_alerts,
    usd_price_fr,
    warning_fr,
)
from harness_lab.cloud_prices import (
    PriceRefused,
    far_changes,
    fields_of,
    label_of,
    read_typed,
    to_saved,
)
from harness_lab.config import CloudModel, CloudPricing
from harness_lab.config import mo_fr as _mo
from harness_lab.context.render import render_chat_body
from harness_lab.context.segments import Part, SegmentKind
from harness_lab.messages import KeyedError, Lazy, Message, Said, msg, render
from harness_lab.models import catalog, discovery, gguf_meta, probe
from harness_lab.models.cloud_api import create_cloud_engine
from harness_lab.models.cloud_base import CloudEngine, mask_key
from harness_lab.models.cloud_catalog import (
    CatalogModel,
    CatalogState,
    cached_catalog,
    cached_summary,
    excluded_by_name,
    refresh_catalog,
)
from harness_lab.models.engine import CancelToken, SpecializedRole, pooling_of, specialized_role
from harness_lab.models.load_registry import ModelChoice
from harness_lab.models.openai_chat import ChatBody, ProviderError, run_call
from harness_lab.net.factory import create_client
from harness_lab.net.guard import NetworkBlocked
from harness_lab.session.effects import ApiKeySet, SettingWrite, apply_setting, model_choice_writes
from harness_lab.tools.parser import tool_call_id
from harness_lab.trace.journal import get_journal
from harness_lab.trace.scope import scoped

# Story 24: below this RAM available at launch, the memory check warns whatever the budget.
MEMORY_WARN_MB = 1024
# E1: a budget the free RAM lowers stays an information down to this size.
RAM_LIMITED_WARN_MB = 4096
NETWORK_CHECK_TIMEOUT = 3.0
PROBE_TIMEOUT_S = 300  # lot E: the probe also reads a first batch of 512 tokens
PROBE_POLL_S = 0.2  # story 24: how often a hot switch's probe looks at « Arrêter »


def _m(key: str, /, **kw: Any) -> Message:
    """`diagnostic.{key}`, kept as a `Message`: a piece of a text, rendered with it."""
    return Message(f"diagnostic.{key}", **kw)


def _cat(*parts: Any) -> Lazy:
    """Pieces written one after the other, each in the language of the text they end in."""
    return Lazy(lambda lang: "".join(render(p, lang) for p in parts))


def _catalog_notices(entry: CloudModel) -> list[Message]:
    """C3 (F7, T5): what the choice of a catalog model says besides: its default settings,
    and its unknown price (decision 2: chosen, « non compté » in the spend). T10: a model
    declared by hand under a name the lists leave out stays choosable, and says so."""
    if not entry.from_catalog:
        return [_m("cloud.name_excluded")] if excluded_by_name(entry.model) else []
    notices = [_m("cloud.catalog_defaults")]
    if entry.pricing is None:
        notices.append(_m("cloud.price_unknown"))
    return notices


def _probe_argv(path: str, window: int) -> list[str]:
    """AD-7: the probe's child process, at the window the engine loads it with (lot E, E2),
    the path last. Story 24: the seam the tests and the E2E launcher replace."""
    return [sys.executable, "-m", "harness_lab.models.probe", "--window", str(window), path]


def _run_probe(
    argv: list[str], cancel: CancelToken | None, timeout: float
) -> subprocess.CompletedProcess[str] | None:
    """Story 24: run the probe's child, waiting by slices of `PROBE_POLL_S` so that
    « Arrêter » (`cancel`) kills it at once: `None` then, nothing read. Past `timeout`, the
    child is killed and `subprocess.TimeoutExpired` raised (lot E: time, not the file). The
    output is read as UTF-8 (the child writes ASCII JSON), invalid bytes replaced."""
    proc = subprocess.Popen(
        argv,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    deadline = time.monotonic() + timeout
    while True:
        try:
            out, err = proc.communicate(timeout=PROBE_POLL_S)
        except subprocess.TimeoutExpired:
            pass  # retrying `communicate` loses no output
        else:
            if cancel is not None and cancel.cancelled:
                return None  # ended in the slice « Arrêter » was pressed: stopped all the same
            return subprocess.CompletedProcess(argv, proc.returncode, out, err)
        if cancel is not None and cancel.cancelled:
            proc.kill()  # TerminateProcess on Windows: immediate; the probe writes nothing
            proc.communicate()  # reap the child
            return None
        if time.monotonic() >= deadline:
            proc.kill()
            out, err = proc.communicate()
            raise subprocess.TimeoutExpired(argv, timeout, output=out, stderr=err)


@dataclass
class DiagnosticResult:
    ready: bool
    blocking_checks: list[str] = field(default_factory=list)
    candidates: list[discovery.ModelCandidate] = field(default_factory=list)
    model_path: str | None = None  # the file the caller must load now, if any
    saved: bool = False  # `select_model`: the choice was recorded in settings.json
    message_text: str | None = None  # `select_model`: the outcome, in the session's language
    cloud_model: CloudModel | None = None  # the cloud model the caller must boot now, if any
    # Story 18: the served model (`discovery.ModelCandidate`, `source = server`) the caller
    # must boot now, if any.
    server: discovery.ModelCandidate | None = None
    # Story 17: `model_path` or `cloud_model` is a hot switch for the application session,
    # which saves the choice after a success (nothing written yet).
    hot: bool = False


class Refused(Exception):
    """A diagnostic intention refused with its reason (session language); nothing was written."""

    def __init__(self, reason_text: str) -> None:
        super().__init__(reason_text)
        self.reason_text = reason_text


class UnknownProvider(LookupError):
    """C5a (AD-15): no enabled cloud provider has this id; the web answers 404."""


# C5a (decision 12): a provider's logo, a file of `web/static/logos/` whose source
# `logos/SOURCES.md` gives; none: the page shows its initials.
PROVIDER_LOGOS = {
    "mistral": "mistral.png",
    "anthropic": "claude.png",
    "openai": "openai.png",
    "google": "gemini.png",
    "groq": "groq.png",
    "openrouter": "openrouter.png",
}


def _initials(name: str) -> str:
    """« OpenRouter » → « OR », « Groq » → « G »: the capitals, two at most."""
    capitals = [c for c in name if c.isupper()]
    return "".join(capitals[:2]) or name[:1].upper()


def _price(input_usd: float | None, output_usd: float | None) -> dict[str, float] | None:
    if input_usd is None or output_usd is None:
        return None
    return {"input_usd_per_mtok": input_usd, "output_usd_per_mtok": output_usd}


def _declared_option(entry: CloudModel) -> dict[str, object]:
    """C5a: a declared model of a provider, an option of its card's menu."""
    pricing = entry.pricing
    return {
        "id": entry.model,
        "ref": entry.id,
        "label": entry.model,
        "window": entry.context,
        "tools": entry.tools,
        "reasoning": entry.reasoning is not None,
        "price": _price(pricing.input_usd_per_mtok, pricing.output_usd_per_mtok)
        if pricing
        else None,
        "publisher": None,
        "declared": True,
        "gone": False,
    }


def _listed_option(provider_id: str, row: CatalogModel) -> dict[str, object]:
    """C5a: a model of a provider's list, an option of its card's menu."""
    return {
        "id": row.id,
        "ref": config.catalog_model_id(provider_id, row.id),
        "label": row.label,
        "window": row.context,
        "tools": row.tools,
        "reasoning": row.reasoning,
        "price": _price(row.input_usd_per_mtok, row.output_usd_per_mtok),
        "publisher": row.upstream,
        "declared": False,
        "gone": False,
    }


CloudFactory = Callable[[CloudModel, SecretStr], CloudEngine]


class DiagnosticSession:
    """The only session that exists while HarnessLab has no confirmed model."""

    def __init__(
        self,
        cfg: config.Config,
        port: int,
        cloud_factory: CloudFactory | None = None,
        today: Callable[[], date] = date.today,
    ) -> None:
        self.cfg = cfg
        self._today = today  # G3: the day the prices' age is counted at (injected by tests)
        self.port = port
        selected = cfg.selected_model or {}
        self.selected_model_path: str | None = (
            selected["ref"] if selected.get("kind") == "file" else None
        )
        self.selected_cloud: str | None = (
            selected["ref"] if selected.get("kind") == "cloud" else None
        )
        # C3: a saved catalog model, `(provider, model)`, checked again against its list.
        self._selected_catalog: tuple[str, str] | None = (
            (selected["provider"], selected["model"]) if "provider" in selected else None
        )
        self.selected_server: str | None = (  # story 18: `ollama/{name}`, `llama_server/{file}`
            selected["ref"] if selected.get("kind") == "server" else None
        )
        # Set once a model is handed out for loading: from then on a choice is a hot switch
        # (story 17). What is loaded is the application session's to say.
        self.handed_out = False
        # Languages (3/5): the application session's language, for the cloud texts; `create_app`
        # binds it to `AppSession.language` (the launch's language until then).
        self.language: Callable[[], str] = lambda: cfg.language
        self.state = "diagnostic"
        self.last_result: DiagnosticResult | None = None
        # CAP-4: off at launch (`discovery.discover` skips the Hugging Face cache and LM
        # Studio); turned on once, by `search_more`, for the rest of the session.
        self._extended = False
        # E2: a saved choice taken back at once (`run`); the full search, its probes and the
        # network check go on in `finish_launch`, after the boot. True until it publishes.
        self.searching = False
        # E2 (review): the launch's local load (`hand_to`), awaited before the background
        # probes; the thread probing in the background (`_background.on`), whose memory or
        # time failures leave the file « found », probed again when chosen.
        self._launch_boot: Any = None
        # U6: « Tout installer » opened by itself, for this launch: kept in memory when
        # settings.json cannot hold it (`None`: the file says).
        self._setup_open: bool | None = None
        self._background = threading.local()
        self._lock = threading.Lock()
        self._tests = 0  # « Tester » runs, for their `diag.{n}` ids (AD-21)
        # model id -> its last « Tester » outcome, for the page opened after it
        self._last_tests: dict[str, dict[str, object]] = {}
        # C5a: each provider's last list reading (its error, « clé refusée »), lost at exit.
        self._catalog_states: dict[str, CatalogState] = {}
        # C5a: each provider's key generation, raised by `set_provider_key`: a reading begun
        # with a former key never overwrites the state of the new key's reading.
        self._key_generations: dict[str, int] = {}
        self._catalog_lock = threading.Lock()
        # C5a: the transport of the list readings, for tests only (`httpx.MockTransport`).
        self.catalog_transport: httpx.BaseTransport | None = None
        self._cloud_factory = cloud_factory or (
            lambda entry, key: create_cloud_engine(
                entry,
                key,
                connect_timeout_s=cfg.cloud_connect_timeout_s,
                read_timeout_s=cfg.cloud_read_timeout_s,
            )
        )
        self._emit_state(self._t("starting"))

    def _t(self, key: str | Message, /, **kw: Any) -> str:
        """`diagnostic.{key}` (or a `Message`) in the session's language, keeping its
        `Message` for the terminal (`Said`)."""
        message = key if isinstance(key, Message) else _m(key, **kw)
        return Said(message, self.language())

    def _rendered(self, value: Any) -> str:
        """A text written elsewhere: a `Message` (or our own keyed error) in the session's
        language, kept for the terminal; a plain text (a third party's) as it is."""
        if isinstance(value, KeyedError):
            value = value.message
        return Said(value, self.language()) if isinstance(value, Message) else str(value)

    def _cause(self, exc: BaseException) -> str:
        """A `harness_error`'s cause: our own keyed error in the session's language, a
        third party's text as it is."""
        return self._rendered(exc)

    def _error(
        self,
        message_text: str,
        cause: str | None,
        effect_text: str,
        *,
        probe_path: str | None = None,
    ) -> None:
        payload: dict[str, str | None] = {
            "message_text": message_text,
            "cause": cause,
            "effect_text": effect_text,
        }
        if probe_path is not None:
            # A file's failed probe: the Models page shows it on the model's card, not among
            # the workstation checks.
            payload["source"] = "probe"
            payload["path"] = probe_path
        get_journal().emit("harness_error", payload)

    def _emit_state(self, reason_text: str) -> None:
        get_journal().emit("session_state", {"state": self.state, "reason_text": reason_text})

    def _emit_check(
        self,
        check: str,
        status: str,
        message_text: str,
        action_text: str | None = None,
        *,
        blocking: bool,
    ) -> None:
        get_journal().emit(
            "diagnostic_check",
            {
                "check": check,
                "status": status,
                "message_text": message_text,
                "action_text": action_text,
                "blocking": blocking,
            },
        )

    def check_memory(self) -> None:
        """AD-8, story 24: the RAM read at launch and the budget the session refuses with
        (the same `Config.memory_budget`, computed once), with how it was reached. `warn`,
        never blocking, when the RAM could not be read, when it limits the dynamic budget
        below its cap, when it is low, or when a fixed budget exceeds it."""
        budget = self.cfg.memory_budget

        def mo(n: int) -> Lazy:  # « 4 096 » in French, « 4,096 » in English
            return Lazy(lambda lang: _mo(n, lang))

        figures = _cat(
            _m("memory.figures", size=mo(budget.bytes), calc=Lazy(budget.calc_fr)),
            " ",
            Lazy(budget.gpu_fr),  # B2: the graphics card seen, or none
        )
        if not budget.measured or budget.available_bytes is None:
            action = self._t(
                "memory.fixed_action" if budget.mode == "fixed" else "memory.cap_action"
            )
            self._emit_check(
                "memory",
                "warn",
                self._t("memory.not_measured", figures=figures),
                action,
                blocking=False,
            )
            return
        available = budget.available_bytes
        ram = (
            _m("memory.ram_total", total=mo(budget.total_bytes), available=mo(available))
            if budget.total_bytes
            else _m("memory.ram_available", available=mo(available))
        )
        if budget.mode == "fixed" and budget.bytes > available:
            where = _m(
                "memory.where_total"
                if budget.total_bytes and budget.bytes > budget.total_bytes
                else "memory.where_available"
            )
            why = self._t("memory.fixed_over", where=where)
        elif budget.ram_limited and budget.bytes < RAM_LIMITED_WARN_MB * 1024 * 1024:
            why = self._t("memory.ram_limited")
        elif budget.ram_limited:
            # E1: a budget of 4 096 Mo or more is enough for the demo: an information, not a
            # warning (« fermez des applications » was too much on a 32 Go machine).
            follows = _cat(figures, " ", _m("memory.ram_follows"))
            self._emit_check(
                "memory", "ok", self._t("memory.measured", ram=ram, figures=follows), blocking=False
            )
            return
        elif available < MEMORY_WARN_MB * 1024 * 1024:
            why = self._t("memory.low")
        else:
            self._emit_check(
                "memory", "ok", self._t("memory.measured", ram=ram, figures=figures), blocking=False
            )
            return
        self._emit_check(
            "memory",
            "warn",
            self._t("memory.measured", ram=ram, figures=figures),
            why,
            blocking=False,
        )

    def check_port(self) -> None:
        self._emit_check("port", "ok", self._t("port", port=self.port), blocking=False)

    def check_network(self) -> None:
        with scoped(origin="diagnostic"):
            client = create_client(timeout=NETWORK_CHECK_TIMEOUT)
            try:
                client.head(f"https://{self.cfg.connectivity_probe_host}")
            except (httpx.HTTPError, NetworkBlocked):
                # AD-16: no exception crosses the session boundary. A host
                # refused by the guard (e.g. outside the allow-list in tests)
                # is reported exactly like an unreachable one.
                self._emit_check(
                    "network",
                    "warn",
                    self._t("network.unavailable"),
                    self._t("network.offline_action"),
                    blocking=False,
                )
            else:
                self._emit_check("network", "ok", self._t("network.available"), blocking=False)
            finally:
                client.close()

    def _probe_candidate(
        self, candidate: discovery.ModelCandidate, cancel: CancelToken | None = None
    ) -> None:
        """AD-7: probe `candidate` in a child process. Story 24: `cancel` (a hot switch's
        load token; never the launch's diagnostic, which has no « Arrêter ») kills the child
        at once; then nothing is touched: neither the candidate, nor `failed_probes`, nor
        the journal."""
        assert candidate.path is not None
        proc = None

        def stopped() -> bool:  # « Arrêter », even in the slice where the child ended
            return cancel is not None and cancel.cancelled

        try:
            # Lot E (E2): at the window the engine loads it with (the path stays last).
            argv = _probe_argv(candidate.path, self.cfg.context_window)
            proc = _run_probe(argv, cancel=cancel, timeout=PROBE_TIMEOUT_S)
            if proc is None or stopped():  # the load is stopped: nothing said about the file
                return
            last_line = proc.stdout.strip().splitlines()[-1]
            result = probe.ProbeResult.model_validate_json(last_line)
        except Exception as exc:  # noqa: BLE001 - any probe failure marks the file incompatible
            if stopped():
                return
            if isinstance(exc, subprocess.TimeoutExpired):  # lot E: time, not the file
                self._probe_transient(candidate, probe.transient_fr(), str(exc))
                return
            # Only a native crash of the load says something about the file. Exit code 1 is
            # a Python error (config, guard...); no process, the environment.
            if proc is not None and proc.returncode not in (0, 1):
                self._persist(lambda: probe.record_failure(candidate.path, _m("probe.unconfirmed")))
            self._error(
                self._t("probe.failed", path=candidate.path),
                self._cause(exc),
                self._t("probe.marked_incompatible"),
                probe_path=candidate.path,
            )
            candidate.status = "incompatible"
            # A `Message` (French as a text): `/api/diagnostic` renders it in its language.
            candidate.reason = _m("probe.unconfirmed")
            return

        if stopped():
            return
        if result.ok:
            candidate.architecture = result.architecture
            candidate.size_label = result.size_label
            self._persist(lambda: probe.record_success(result))
            return
        if result.transient:  # lot E: memory or time, not the file: never remembered
            self._probe_transient(candidate, result.reason or probe.transient_fr(), result.detail)
            return

        self._error(
            # N7: the reason as a `Message` (as the catalog does), so it is rendered in the
            # session's language and not left in the French text the probe wrote.
            self._t("probe.incompatible", reason=discovery.reason_message(result.reason)),
            # Lot E (E6): the loader's own message, as the technical detail.
            result.detail or result.reason,
            self._t("probe.marked_incompatible"),
            probe_path=candidate.path,
        )
        candidate.status = "incompatible"
        candidate.reason = result.reason
        self._persist(
            lambda: probe.record_failure(candidate.path, result.reason or _m("probe.unconfirmed"))
        )

    def _probe_transient(
        self, candidate: discovery.ModelCandidate, reason_text: str, detail: str | None
    ) -> None:
        """Lot E: the probe lacked memory or time. Unusable for now, never remembered: the
        file is probed again when chosen. E2 (review): in the background search, beside the
        model just loaded, the file stays « found », unprobed, without any error."""
        if getattr(self._background, "on", False):
            return
        cause = detail or self._rendered(reason_text)
        self._error(
            self._t("probe.unmeasured", path=candidate.path),
            cause,
            self._t("probe.unmeasured_effect"),
            probe_path=candidate.path,  # the card becomes « incompatible »: shown there
        )
        candidate.status, candidate.reason = "incompatible", reason_text

    def _persist(self, write: Callable[[], None]) -> bool:
        """AD-16: a settings.json write failure is traced, never fatal. True if written."""
        try:
            write()
            return True
        except OSError as exc:
            self._error(
                self._t("settings_write.message"),
                self._cause(exc),
                self._t("settings_write.effect"),
            )
            return False

    def _handle_unexpected(self, exc: Exception, *, keep: bool = False) -> DiagnosticResult:
        """AD-16: no exception crosses the session boundary, not even an unforeseen one. E2:
        `keep` (the quick decision, the background search) traces it only: the model handed
        out, if any, stays."""
        self._error(self._t("unexpected.message"), self._cause(exc), self._t("unexpected.effect"))
        if keep:
            return self.last_result or DiagnosticResult(ready=False)
        self._emit_check(
            "model",
            "fail",
            self._t("unexpected.check"),
            self._t("unexpected.action"),
            blocking=False,
        )
        self.last_result = DiagnosticResult(ready=False, candidates=[])
        return self.last_result

    def check_model(self) -> DiagnosticResult:
        with self._lock:
            try:
                return self._check_model_locked()
            except Exception as exc:  # noqa: BLE001 - AD-16: never let the thread die silently
                return self._handle_unexpected(exc)

    def search_more(self) -> DiagnosticResult:
        """CAP-4: « Chercher d'autres modèles sur ce PC » button: the Hugging Face cache and
        LM Studio's folders on for discovery, once for the rest of the session, and
        refreshes the candidates of the last result without changing what is ready or
        blocking."""
        return self._search_again(extended=True)

    def chat_ready(self) -> bool | None:
        """U6: whether a chat model of this workstation (a file or a local server's) is usable;
        `None` while the launch's search has not said."""
        result = self.last_result
        if result is not None:
            if any(c.status in ("found", "server") for c in result.candidates):
                return True
            if not self.searching:
                return False
        return None

    def list_again(self) -> None:
        """U6: a chat model was downloaded: the candidates read again, nothing else changed."""
        self._search_again(extended=self._extended, keep=True)

    def _search_again(self, *, extended: bool, keep: bool = False) -> DiagnosticResult:
        with self._lock:
            try:
                self._extended = extended
                # No probe here: a probe loads full weights, possibly beside the active
                # model, and many files may be found; the chosen one is probed when chosen.
                candidates = self._discover(self.selected_model_path, probe_only=set())
                previous = self.last_result or DiagnosticResult(
                    ready=False, blocking_checks=["model"]
                )
                known = {  # keep earlier probe failures, as `_select_model_locked`
                    c.path: c for c in previous.candidates if c.status == "incompatible" and c.path
                }
                for candidate in candidates:
                    if candidate.path in known and candidate.status == "found":
                        candidate.status = "incompatible"
                        candidate.reason = known[candidate.path].reason
                self.last_result = DiagnosticResult(
                    ready=previous.ready,
                    blocking_checks=previous.blocking_checks,
                    candidates=candidates,
                )
                return self.last_result
            except Exception as exc:  # noqa: BLE001 - AD-16: never let the thread die silently
                return self._handle_unexpected(exc, keep=keep)

    def _discover(
        self,
        explicit_path: str | None,
        probe_only: set[str] | None = None,
        reprobe: frozenset[str] | set[str] = frozenset(),
        report_progress: bool = False,
        plan_only: list[tuple[discovery.ModelCandidate, list[discovery.ModelCandidate]]]
        | None = None,
    ) -> list[discovery.ModelCandidate]:
        """Every candidate, architecture from the probe cache. Unprobed files are probed in a
        child process, all of them or only those in `probe_only`. Lot E (E2): a file whose
        entry is an older probe's or incomplete (`probe.measured`) is probed again only when
        in `reprobe` (the model about to boot, nothing loaded yet); the others are measured
        again when chosen (`AppSession._load`, after the release). A remembered failure of
        the current probe wins over an older success: no endless reprobe.

        Story 3 (corrections): with `report_progress` (the launch search only), one
        `diagnostic_progress{done: 0, total}` once the cache has been read (`total` = the
        probes actually needed), then one after each probe. Several Ollama tags sharing one
        blob are probed once; the others take its outcome. R1: their headers are read for
        the model table in the background (`catalog.warm_headers`). E2: with `plan_only`, no
        probe: the files to probe, with their siblings, are appended to it."""
        candidates = discovery.discover(explicit_path, extended=self._extended)
        # R1: the model table's headers read now, beside the probes, not by the first
        # `/api/diagnostic` after the search.
        catalog.warm_headers(candidates)
        to_probe: list[discovery.ModelCandidate] = []
        siblings: dict[str, list[discovery.ModelCandidate]] = {}
        for candidate in candidates:
            if candidate.status == "server" and candidate.gguf_path:
                # E1 (revue): a served embedding or encoder model (Ollama's `nomic-embed-text`)
                # is no chat model either: never chosen, by the API nor from a saved choice.
                served_role = _specialized_role(candidate.gguf_path)
                if served_role is not None:
                    candidate.status = "incompatible"
                    candidate.reason = Message(
                        "models.capabilities.encoder"
                        if served_role == "encoder"
                        else "models.capabilities.pooling"
                    )
                continue
            if candidate.status != "found" or not candidate.path:
                continue
            path = candidate.path
            role = _specialized_role(path)
            if role is not None:
                # Lot 5c-1: `{arch}.pooling_type` in its header, wherever it lies (models
                # folder, HF cache, LM Studio): never a chat model, never probed nor chosen.
                # E1: nor an encoder architecture (`modern-bert`), before any load.
                candidate.status = "incompatible"
                candidate.reason = Message(
                    "models.capabilities.encoder"
                    if role == "encoder"
                    else "models.capabilities.pooling"
                )
                continue
            probing = probe_only is None or path in probe_only
            entry = probe.probed_entry(path)
            if entry is not None and probe.measured(path):
                candidate.architecture = entry.get("architecture")
                candidate.size_label = entry.get("size_label")
            elif (failed := probe.failed_entry(path)) is not None:
                # Remembered failure: no reprobe, same reason.
                candidate.status, candidate.reason = "incompatible", failed.get("reason")
            elif probing and (entry is None or path in reprobe):
                if path in siblings:
                    siblings[path].append(candidate)
                else:
                    siblings[path] = []
                    to_probe.append(candidate)
            elif entry is not None:
                candidate.architecture = entry.get("architecture")
                candidate.size_label = entry.get("size_label")
        if plan_only is not None:  # E2: the background search probes them itself
            plan_only.extend((candidate, siblings[candidate.path]) for candidate in to_probe)
            return candidates
        total = len(to_probe)
        self._emit_progress(0, total, report_progress)
        for done, candidate in enumerate(to_probe, start=1):
            self._probe_one(candidate, siblings[candidate.path])
            self._emit_progress(done, total, report_progress)
        return candidates

    def _probe_one(
        self, candidate: discovery.ModelCandidate, siblings: list[discovery.ModelCandidate]
    ) -> None:
        """Probe `candidate`; the Ollama tags sharing its blob take its outcome."""
        self._probe_candidate(candidate)
        for sibling in siblings:
            sibling.architecture, sibling.size_label = candidate.architecture, candidate.size_label
            sibling.status, sibling.reason = candidate.status, candidate.reason

    def _emit_progress(self, done: int, total: int, report: bool) -> None:
        if report:
            get_journal().emit("diagnostic_progress", {"done": done, "total": total})

    def _hand_out(
        self,
        chosen: discovery.ModelCandidate,
        candidates: list[discovery.ModelCandidate],
        notice_text: str | Message = "",
    ) -> DiagnosticResult:
        """`chosen` is the file to load now; from here on, a choice is a hot switch."""
        self.handed_out = True
        self._emit_check(
            "model",
            "warn" if notice_text else "ok",
            self._t("model.retained_file", notice=notice_text, name=chosen.name, path=chosen.path),
            blocking=False,
        )
        self.last_result = DiagnosticResult(
            ready=True, candidates=candidates, model_path=chosen.path
        )
        return self.last_result

    def _emit_cloud_warnings(self) -> None:
        # AD-20: left out, never blocking; J9: the cloud embeddings too.
        for error_text in (*self.cfg.cloud_models[1], *self.cfg.cloud_embeddings[1]):
            self._emit_check("cloud", "warn", self._rendered(error_text), blocking=False)

    def _hand_out_cloud(
        self, entry: CloudModel, candidates: list[discovery.ModelCandidate]
    ) -> DiagnosticResult:
        """The saved cloud model, taken back: AD-21, no request, no new warning."""
        self.handed_out = True
        self._emit_check(
            "model",
            "ok",
            self._t("model.retained_saved_cloud", model=entry.model, provider=entry.provider),
            blocking=False,
        )
        self.last_result = DiagnosticResult(ready=True, candidates=candidates, cloud_model=entry)
        return self.last_result

    def _check_model_locked(self) -> DiagnosticResult:
        self._emit_cloud_warnings()
        saved = self.selected_model_path
        # Lot E (E2): the saved file, about to boot, is measured again if its entry is old.
        candidates = self._discover(
            saved, reprobe={saved} if saved else set(), report_progress=True
        )
        notice_text: str | Message = ""
        if self.selected_cloud:
            entry, reason = self._saved_cloud()
            if entry is not None and reason is None:  # AD-21: no request, no new warning
                return self._hand_out_cloud(entry, candidates)
            notice_text = _m("model.notice_cloud", reason=reason)
        if self.selected_server:
            served = _served(candidates, self.selected_server)
            if served is not None:  # still served: taken back, never launched (story 18)
                return self._hand_out_server(served, candidates, _m("model.previous_launch"))
            listed = next((c for c in candidates if c.ref == self.selected_server), None)
            why = listed.reason if listed is not None and listed.reason else _m("model.server_gone")
            notice_text = _m(
                "model.notice_server",
                ref=self.selected_server,
                why=Lazy(lambda lang: render(why, lang).rstrip(".")),
            )
        if saved:
            chosen = _usable(candidates, saved)
            if chosen:
                return self._hand_out(chosen, candidates)
            notice_text = _m("model.notice_file", path=saved)

        files = [c for c in candidates if c.status == "found" and c.path]
        distinct = {c.path for c in files}  # several Ollama tags may share one blob
        if len(distinct) == 1:
            return self._hand_out(files[0], candidates, notice_text)
        if len(distinct) > 1:
            default = next(
                (
                    c
                    for c in files
                    if Path(c.path).name.lower() == config.DEFAULT_MODEL_FILE.lower()
                ),
                None,
            )
            if default is not None:
                return self._hand_out(default, candidates, notice_text)
            self._emit_check(
                "model",
                "warn",
                self._t("model.several", notice=notice_text),
                self._t("model.several_action"),
                blocking=True,
            )
            self.last_result = DiagnosticResult(
                ready=False, blocking_checks=["model"], candidates=candidates
            )
            return self.last_result

        servers = [c for c in candidates if c.status == "server"]
        if servers:  # story 18: never chosen by default, since Ollama would load it
            self._emit_check(
                "model",
                "warn",
                self._t("model.served_only", notice=notice_text, count=len(servers)),
                self._t("model.served_only_action"),
                blocking=True,
            )
            self.last_result = DiagnosticResult(
                ready=False, blocking_checks=["model"], candidates=candidates
            )
            return self.last_result

        if candidates:
            listed = [
                (c.source, c.path or c.server_url or "?", c.reason or c.status) for c in candidates
            ]
            details: str | Lazy | Message = Lazy(
                lambda lang: "; ".join(
                    msg("diagnostic.model.detail", lang, source=s, where=w, reason=render(r, lang))
                    for s, w, r in listed
                )
            )
        else:
            details = _m("model.no_candidate")
        self._emit_check(
            "model",
            "fail",
            self._t("model.none", notice=notice_text, sources=_m("model.searched_sources")),
            self._t("model.none_action", details=details),
            blocking=True,
        )
        self.last_result = DiagnosticResult(
            ready=False, blocking_checks=["model"], candidates=candidates
        )
        return self.last_result

    def select_model(self, path: str, *, hot: bool = False) -> DiagnosticResult:
        """Intention `select_model` (AD-3): exactly this file, or its reason. `hot`: a model
        was handed out already, so the file is neither probed here nor saved: the result is a
        hot switch for the application session (story 17)."""
        with self._lock:
            try:
                return self._select_model_locked(_normalize(path), hot)
            except Exception as exc:  # noqa: BLE001 - AD-16: never let the thread die silently
                return self._handle_unexpected(exc)

    def _select_model_locked(self, path: str, hot: bool) -> DiagnosticResult:
        # Probe only the chosen file, and not here for a hot switch: a probe loads full
        # weights, so the application session probes it once the active model is released.
        candidates = self._discover(
            path, probe_only=set() if hot else {path}, reprobe=set() if hot else {path}
        )
        previous = self.last_result or DiagnosticResult(ready=False, blocking_checks=["model"])
        known = {  # files only: a served model has no path (story 18)
            c.path: c for c in previous.candidates if c.status == "incompatible" and c.path
        }
        for candidate in candidates:  # keep earlier probe failures of the unprobed others
            if candidate.path != path and candidate.path in known:
                candidate.status, candidate.reason = "incompatible", known[candidate.path].reason
        chosen = _usable(candidates, path)
        if chosen is None:
            listed = next((c for c in candidates if c.path == path), None)
            reason = (listed.reason if listed else None) or _m("model.file_missing")
            # Nothing saved, nothing loaded: the diagnostic stays as it was.
            self.last_result = DiagnosticResult(
                ready=previous.ready,
                blocking_checks=previous.blocking_checks,
                candidates=candidates,
                message_text=self._t("model.not_retained", ref=path, reason=reason),
            )
            return self.last_result
        if hot:
            self.last_result = DiagnosticResult(
                ready=previous.ready,
                blocking_checks=previous.blocking_checks,
                candidates=candidates,
                model_path=chosen.path,
                hot=True,
            )
            return self.last_result

        self.selected_model_path, self.selected_cloud, self.selected_server = (
            chosen.path,
            None,
            None,
        )
        saved = self._save_choice("file", chosen.path)
        result = self._hand_out(chosen, candidates)
        result.saved = saved
        result.message_text = self._t(
            "model.chosen_file",
            name=chosen.name,
            not_saved="" if saved else _m("model.not_saved_launches"),
        )
        return result

    def _hand_out_server(
        self,
        chosen: discovery.ModelCandidate,
        candidates: list[discovery.ModelCandidate],
        why_text: str | Message = "",
    ) -> DiagnosticResult:
        """`chosen`, a served model, is the model to prepare now (story 18). Lot E (E1): a
        llama-server launched with a context much larger than the window is a warning."""
        self.handed_out = True
        warning = _cat(" ", chosen.warning_text) if chosen.warning_text else ""
        self._emit_check(
            "model",
            "warn" if warning else "ok",
            self._t(
                "model.retained_server",
                name=chosen.name,
                provider=chosen.provider,
                url=chosen.server_url,
                why=why_text,
                warning=warning,
            ),
            blocking=False,
        )
        self.last_result = DiagnosticResult(ready=True, candidates=candidates, server=chosen)
        return self.last_result

    def select_server(self, ref: str, *, hot: bool = False) -> DiagnosticResult:
        """Intention `select_model{kind: server}` (story 18): the model `ref` as the servers
        list it now, or its reason. Same path as a file: before any model is handed out, saved
        and prepared now; after (`hot`), a hot switch for the application session."""
        with self._lock:
            try:
                return self._select_server_locked(ref.strip(), hot)
            except Exception as exc:  # noqa: BLE001 - AD-16: never let the thread die silently
                return self._handle_unexpected(exc)

    def _select_server_locked(self, ref: str, hot: bool) -> DiagnosticResult:
        candidates = self._discover(None, probe_only=set())  # read again: is it still served?
        previous = self.last_result or DiagnosticResult(ready=False, blocking_checks=["model"])
        known = {  # files only: a served model has no path (story 18)
            c.path: c for c in previous.candidates if c.status == "incompatible" and c.path
        }
        for candidate in candidates:  # keep earlier probe failures of the unprobed files
            if candidate.path in known and candidate.status == "found":
                candidate.status, candidate.reason = "incompatible", known[candidate.path].reason
        chosen = _served(candidates, ref)
        if chosen is None:
            listed = next((c for c in candidates if c.ref == ref), None)
            reason = (listed.reason if listed else None) or _m("model.not_served")
            self.last_result = DiagnosticResult(
                ready=previous.ready,
                blocking_checks=previous.blocking_checks,
                candidates=candidates,
                message_text=self._t("model.not_retained", ref=ref, reason=reason),
            )
            return self.last_result
        if hot:
            self.last_result = DiagnosticResult(
                ready=previous.ready,
                blocking_checks=previous.blocking_checks,
                candidates=candidates,
                server=chosen,
                hot=True,
            )
            return self.last_result
        self.selected_server, self.selected_model_path, self.selected_cloud = ref, None, None
        saved = self._save_choice("server", ref)
        result = self._hand_out_server(chosen, candidates)
        result.saved = saved
        result.message_text = self._t(
            "model.chosen_server",
            name=chosen.name,
            provider=chosen.provider,
            not_saved="" if saved else _m("model.not_saved_launches"),
        )
        return result

    def _save_choice(self, kind: str, ref: str, entry: CloudModel | None = None) -> bool:
        """AD-20: `selected_model = {kind, ref}` (C3: `{kind, provider, model}` for a catalog
        model, and the provider's last choice, F4), by the single applier (AD-23)."""

        def write() -> None:
            for effect in model_choice_writes(kind, ref, entry):
                apply_setting(effect)

        return self._persist(write)

    def hand_to(self, app_session: Any, result: DiagnosticResult, *, launch: bool = False) -> None:
        """Boot the model `result` hands out on `app_session`: the cloud model, else the file.
        At launch (`launch`), a ready result without file still boots (a server only), so the
        session leaves `diagnostic` with its reason. The same path for the cli and the web."""
        future = None
        if result.cloud_model is not None:
            future = app_session.boot_cloud(result.cloud_model)
        elif result.server is not None:
            future = app_session.boot_server(result.server)
        elif result.model_path:
            future = app_session.boot(result.model_path, _name(result, result.model_path))
        elif launch and result.ready:
            app_session.boot(None)  # a server only: no model, the session says why
        elif launch:
            app_session.no_model_ready()  # Z8: nothing runs any more, a model is to be chosen
        if launch and result.cloud_model is None:  # E2 (review): no RAM race for a cloud one
            self._launch_boot = future
        if hasattr(future, "add_done_callback"):  # lot E: a boot left without any model
            future.add_done_callback(lambda f: self._booted(f, _loaded(app_session)))

    def _booted(self, future: Any, loaded: Callable[[], bool]) -> None:
        """Lot E (E4): the launch's load ended `cancelled` (« Arrêter ») or `error` with no
        model loaded: the diagnostic blocks again, as after a hot switch."""
        try:
            status = future.result()
        except Exception:  # noqa: BLE001 - the session traced it (AD-16)
            status = "error"
        if status not in ("cancelled", "error") or loaded():
            return
        self._block(
            self._t("model.none_loaded_stopped" if status == "cancelled" else "model.none_loaded"),
            self._t("model.choose_below"),
        )

    def _block(self, message_text: str, action_text: str) -> None:
        """No model is active any more: the diagnostic is no longer `ready`."""
        with self._lock:
            if self.last_result is not None:
                self.last_result.ready, self.last_result.blocking_checks = False, ["model"]
        self._emit_check("model", "fail", message_text, action_text, blocking=True)

    def switch(self, app_session: Any, result: DiagnosticResult) -> tuple[str, bool]:
        """Story 17: the hot switch `result` asks for, on `app_session` (class b, AD-3). Raises
        its `SendRefused` (state, budget). Returns the French answer and whether a load
        started. The probe is this session's single probe code (AD-7)."""
        entry = result.cloud_model
        path = result.model_path or ""
        if entry is not None:
            choice = ModelChoice("cloud", entry.id, entry)
        elif result.server is not None:
            choice = ModelChoice.served(result.server)
        else:
            choice = ModelChoice("file", path, name=_name(result, path))
        message_text, future = app_session.switch_model(choice, probe=self.probe_path)
        if future is not None:
            loaded = _loaded(app_session)
            future.add_done_callback(lambda f: self._switched(choice, f, loaded))
        return message_text, future is not None

    def _switched(
        self, choice: ModelChoice, future: Any, loaded: Callable[[], bool] = lambda: True
    ) -> None:
        """A hot switch ended. `ok`: nothing blocks any more, and the choice is the saved one
        only if settings.json holds it. `error` (no model active any more): the diagnostic
        blocks again (no longer `ready`). `restored`: unchanged.
        `cancelled` (lot E, E4): unchanged, unless no model is active any more (`loaded`)."""
        try:
            status = future.result()
        except Exception:  # noqa: BLE001 - the session traced it (AD-16)
            status = "error"
        if status == "cancelled":
            if not loaded():
                self._block(self._t("model.none_loaded_stopped"), self._t("model.choose_below"))
            return
        label: str | Message
        if choice.entry is not None:
            label = _m(
                "model.cloud_label", model=choice.entry.model, provider=choice.entry.provider
            )
        elif choice.kind == "server":
            label = _m("model.server_label", name=choice.label, provider=choice.provider)
        else:
            label = choice.file_name
        if status == "error":
            self._block(
                self._t("model.none_loaded_switch", label=label),
                self._t("model.choose_other"),
            )
            return
        if status != "ok":
            return
        saved = config.read_settings().get("selected_model") == config.selected_model_value(
            choice.kind, choice.ref, choice.entry
        )
        with self._lock:
            if saved:
                self.selected_model_path = choice.ref if choice.kind == "file" else None
                self.selected_cloud = choice.ref if choice.kind == "cloud" else None
                self._selected_catalog = (
                    (choice.entry.provider_id, choice.entry.model)
                    if choice.entry is not None
                    and choice.entry.from_catalog
                    and choice.entry.provider_id
                    else None
                )
                self.selected_server = choice.ref if choice.kind == "server" else None
            if self.last_result is not None:
                self.last_result.ready, self.last_result.blocking_checks = True, []
        # Lot E (E1): llama-server launched with a context much larger than the window.
        warning = getattr(choice.server, "warning_text", None) if choice.kind == "server" else None
        self._emit_check(
            "model",
            "ok" if saved and not warning else "warn",
            self._t(
                "model.active",
                label=label,
                not_saved="" if saved else _m("model.switch_not_saved"),
                warning=_cat(" ", warning) if warning else "",
            ),
            blocking=False,
        )

    def probe_path(self, path: str, cancel: CancelToken | None = None) -> str | None:
        """AD-7's probe of `path` in a child process, for the application session's hot
        switch: `None` when the file loads, else why. A failure marks the listed candidate
        incompatible. Runs on the session's worker, without this session's lock. Story 24:
        « Arrêter » (`cancel`) kills the child and answers `None`, nothing recorded: the
        load's next checkpoint sees the stop."""
        candidate = discovery.ModelCandidate(
            source="explicit", status="found", path=path, name=Path(path).name
        )
        self._probe_candidate(candidate, cancel)
        if cancel is not None and cancel.cancelled:
            return None
        listed = self.last_result.candidates if self.last_result else []
        for known in listed:
            if known.path == path:
                known.status, known.reason = candidate.status, candidate.reason
                known.architecture = candidate.architecture or known.architecture
                known.size_label = candidate.size_label or known.size_label
        if candidate.status == "found":
            return None
        return candidate.reason or _m("probe.unconfirmed")

    def first_launch(self) -> bool:
        """AD-21: no `diagnostic_shown` in settings.json yet. Writes it, by the single
        applier; a failed write is ignored (the next launch counts as first again). U6:
        `setup_seen: false` just before it: « Tout installer » opens until a choice is made. A
        workstation that has `diagnostic_shown` without it is an older one: nothing opens."""
        settings = config.read_settings()
        if "diagnostic_shown" in settings:
            return False
        if settings.get("setup_seen") is not True:
            self._setup_open = True  # whatever the file accepts, for this launch
        path = config.settings_path()
        if path.exists():  # a hand-edited file that does not parse is never rewritten
            try:
                valid = isinstance(json.loads(path.read_text(encoding="utf-8")), dict)
            except (OSError, ValueError):
                valid = False
            if not valid:
                return True
        try:
            if "setup_seen" not in settings:
                apply_setting(SettingWrite(key="setup_seen", value=False))
            apply_setting(SettingWrite(key="diagnostic_shown", value=True))
        except OSError:
            pass
        return True

    def setup_waits(self) -> bool:
        """U6: whether « Tout installer » opens by itself: no choice was made since the first
        launch. Read only: showing the screen writes nothing."""
        if self._setup_open is not None:
            return self._setup_open
        try:
            return config.read_settings().get("setup_seen") is False
        except OSError:
            return False

    def setup_chosen(self) -> None:
        """U6: « Tout installer », « Plus tard » or the closing: kept in settings.json, else for
        this launch only (a file that cannot be read or written is left as it is)."""
        self._setup_open = False
        try:
            if config.read_settings().get("setup_seen") is not True:
                apply_setting(SettingWrite(key="setup_seen", value=True))
        except OSError:
            pass

    # ---------- cloud models (story 11, AD-20, AD-21) ----------

    def _saved_cloud(self) -> tuple[CloudModel | None, Any]:
        """The saved cloud model and why it cannot be taken back (`None` when it can). C3: a
        catalog model is looked for again in its provider's last list read (CA4)."""
        if self._selected_catalog is not None:
            try:
                entry = self.cfg.cloud_model_for(*self._selected_catalog)
            except config.CloudChoiceRefused as refused:
                return None, refused.message
            return entry, self._cloud_refusal(entry, entry.id)
        assert self.selected_cloud is not None
        entry = self.cfg.cloud_model(self.selected_cloud)
        return entry, self._cloud_refusal(entry, self.selected_cloud)

    def _cloud_refusal(self, entry: CloudModel | None, model_id: str) -> str | None:
        """Why `entry` can be neither tested nor chosen; `None` when it can. A `Message`
        (French as a text) or a text of `content/cloud.yaml` in the session's language: a
        variable of the text it ends in, or `render`ed."""
        if entry is None:
            return _m("cloud.undeclared", id=model_id)
        if config.cloud_key(entry, self.cfg) is None:
            content = self._cloud_content()
            if config.api_key_host_changed(entry, self.cfg):
                return content.host_changed_text if content else _m("cloud.key_again")
            return fill(content.no_key_text, entry, content) if content else _m("cloud.no_key")
        return config.cloud_unavailable_fr(entry)

    def _cloud_content(self) -> CloudContent | None:
        """`content/cloud.yaml` in the session's language; an invalid translation is traced,
        then the French file answers (AD-19, as `AppSession._localized`)."""
        lang = self.language()
        if lang != config.DEFAULT_LANGUAGE:
            try:
                return load_cloud_content(lang)
            except Exception as exc:  # noqa: BLE001 - AD-19: traced, then French
                self._error(
                    self._t(Message("session.translation_invalid.message", lang=lang)),
                    str(exc),  # a validation message of the file: never translated
                    self._t(Message("session.translation_invalid.effect")),
                )
        try:
            return load_cloud_content(config.DEFAULT_LANGUAGE)
        except Exception as exc:  # noqa: BLE001 - AD-19: traced, never fatal
            self._error(
                self._t("cloud.content_invalid"), str(exc), self._t("cloud.content_invalid_effect")
            )
            return None

    def cloud_rows(self, active: str | None = None) -> dict[str, object]:
        """`/api/diagnostic`: each declared cloud model, its key state (never the key), why
        its buttons are disabled, its mentions and the warning's text; and the common texts.
        `active`: the cloud model the application session has loaded, if any (story 17)."""
        content = self._cloud_content()
        rows = []
        for entry in self.cfg.cloud_models[0]:
            reason = self._cloud_refusal(entry, entry.id)
            price = price_line_fr(entry, self.language())
            rows.append(
                {
                    "id": entry.id,
                    "provider": entry.provider,
                    "model": entry.model,
                    "host": entry.host,
                    "disclosure": disclosure(entry, content),
                    "training_text": (
                        content.training_text.get(entry.training, entry.training)
                        if content
                        else entry.training
                    ),
                    "key_set": config.cloud_key(entry, self.cfg) is not None,
                    # AD-20: where the key comes from, and the variable's name, never its value.
                    "key_source": config.cloud_key_source(entry),
                    "key_env": entry.key_env,
                    "disabled_text": None if reason is None else self._rendered(reason),
                    "selected": entry.id == self.selected_cloud,
                    "loaded": entry.id == active,
                    "test_hint_text": fill(content.test_hint_text, entry, content)
                    if content
                    else "",
                    "warning": self._declared_warning(entry, content) if content else None,
                    "last_test": self._last_tests.get(entry.id),
                    # FinOps: the declared prices, `None` without them.
                    "price_text": None if price is None else self._rendered(price),
                    # C5a: its provider (`None`: a self-contained entry, decision 4).
                    "provider_id": entry.provider_id,
                    "recommended": entry.recommended,
                }
            )
        last_models = config.load_config().cloud_last_models
        return {
            "models": rows,
            "key_hint_text": content.key_hint_text if content else "",
            # G3: the prices read more than 60 days ago, named (provider, model, date); S21:
            # with what the page needs to check and correct each.
            "price_alerts": [
                alert | self._price_row(str(alert["id"]))
                for alert in stale_price_alerts(
                    self.cfg.cloud_models[0], self._today(), self.language()
                )
            ],
            "price_corrected": [self._price_row(m.id) for m in self.cfg.corrected_prices],
            "price_notes": [self._rendered(note) for note in self.cfg.cloud_price_notes],
            "eur_per_usd": self.cfg.eur_per_usd,
            # C5a: one card per enabled provider, without any network call nor list.
            "providers": [
                self._provider_card(provider, content, last_models)
                for provider in self.cfg.cloud_providers
            ],
        }

    def _price_row(self, model_id: str) -> dict[str, object]:
        """S21: a priced model's price in use, field by field, and its provider's page."""
        entry = self.cfg.cloud_model(model_id)
        assert entry is not None and entry.pricing is not None
        provider = self.cfg.cloud_provider(entry.provider_id) if entry.provider_id else None
        return {
            "id": entry.id,
            "provider": entry.provider,
            "model": entry.model,
            "provider_id": entry.provider_id,
            "pricing_url": provider.pricing_url if provider is not None else None,
            "price_text": self._rendered(price_line_fr(entry, self.language())),
            "corrected": any(m.id == model_id for m in self.cfg.corrected_prices),
            "fields": [
                {
                    "key": name,
                    "label_text": render(label_of(name, entry.pricing), self.language()),
                    "value": value,
                }
                for name, value in fields_of(entry.pricing).items()
            ],
        }

    def set_cloud_price(
        self, model_id: str, typed: dict[str, str] | None, confirmed: bool = False
    ) -> dict[str, object]:
        """Intention `cloud_price` (S21): the price of a declared model read again today,
        `typed` (the form's texts) or, `None`, unchanged. Saved in settings.json by the single
        applier, then used at once by every later call, estimate and check of the spending cap.
        A typed price far from the one in use is not saved before it is `confirmed`: the answer
        is then `confirm_texts`, the former and the new price of each such field.
        Raises `Refused`, the price in use kept then."""
        with self._lock:
            entry = next((m for m in self.cfg.cloud_models[0] if m.id == model_id), None)
            declared = self.cfg.declared_price(model_id)
            if entry is None or entry.pricing is None or declared is None:
                raise Refused(self._t("cloud.price_undeclared", id=model_id))
            today = self._today()
            if today < declared.checked:  # the saved price would lose to the declared one
                raise Refused(self._t("cloud.price_clock", model=entry.model))
            try:
                price = (
                    entry.pricing.model_copy(update={"checked": today})
                    if typed is None
                    else read_typed(typed, declared, today)
                )
            except PriceRefused as refused:
                raise Refused(self._rendered(refused.message)) from None
            far = [] if typed is None or confirmed else far_changes(entry.pricing, price)
            if far:
                lang = self.language()
                return {
                    "confirm_texts": [
                        self._t(
                            "cloud.price_far",
                            label=label_of(name, declared),
                            before=usd_price_fr(before, lang),
                            after=usd_price_fr(after, lang),
                        )
                        for name, before, after in far
                    ]
                }
            self._save_cloud_price(entry, price)
        return {
            "message_text": self._t(
                "cloud.price_kept" if typed is None else "cloud.price_saved", model=entry.model
            ),
            "price": self._price_row(model_id),
        }

    def reset_cloud_price(self, model_id: str) -> dict[str, object]:
        """S21: back to the declared price: the one read here leaves settings.json. Raises
        `Refused`, the price in use kept then."""
        with self._lock:
            entry = next((m for m in self.cfg.cloud_models[0] if m.id == model_id), None)
            declared = self.cfg.declared_price(model_id)
            if entry is None or declared is None:
                raise Refused(self._t("cloud.price_undeclared", id=model_id))
            try:
                saved = config.read_settings().get("cloud_prices")
            except OSError as exc:
                cause = exc.strerror or type(exc).__name__
                raise self._price_refused_by_file("cloud.price_file_unread", cause) from None
            others = saved if isinstance(saved, dict) else {}
            effect = SettingWrite(
                key="cloud_prices", value={k: v for k, v in others.items() if k != model_id}
            )
            self._write_cloud_price(entry, declared, effect)
        return {
            "message_text": self._t("cloud.price_shipped", model=entry.model),
            "price": self._price_row(model_id),
        }

    def _save_cloud_price(self, entry: CloudModel, price: CloudPricing) -> None:
        effect = SettingWrite(
            key="cloud_prices", value={entry.id: to_saved(entry, price)}, merge=True
        )
        self._write_cloud_price(entry, price, effect)

    def _write_cloud_price(
        self, entry: CloudModel, price: CloudPricing, effect: SettingWrite
    ) -> None:
        try:
            apply_setting(effect)
        except config.SettingsUnreadable as exc:
            key = "cloud.price_file_invalid" if exc.cause is None else "cloud.price_file_unread"
            raise self._price_refused_by_file(key, exc.cause) from None
        except OSError as exc:
            cause = exc.strerror or type(exc).__name__
            raise self._price_refused_by_file("cloud.price_not_saved", cause) from None
        self.cfg.set_cloud_price(entry.id, price)

    def _price_refused_by_file(self, key: str, cause: str | None) -> Refused:
        """S21: why settings.json kept the former price: its name only, never its path (the
        user's account) nor its content."""
        return Refused(self._t(key, file=config.settings_path().name, cause=cause or ""))

    # ---------- cloud providers' cards (C5a, AD-15, AD-20) ----------

    def _provider(self, provider_id: str) -> config.CloudProvider:
        """AD-15: an enabled provider of the configuration, never anything the page names."""
        provider = self.cfg.cloud_provider(provider_id)
        if provider is None:
            raise UnknownProvider(provider_id)
        return provider

    def _key_state(
        self, provider: config.CloudProvider, state: CatalogState | None
    ) -> tuple[str, str | None]:
        """`(key_state, key_source)`: `refused` when the last reading had the key refused,
        else `stored` (saved), `env`, `reenter` (saved for another host) or `absent`."""
        source = config.provider_key_source(provider, self.cfg)
        error = state.error if state is not None else None
        if (
            source is not None
            and error is not None
            and error.key == "models.cloud_catalog.key_refused"
        ):
            return "refused", source
        if source in ("provider", "file"):
            return "stored", source
        if source == "env":
            return "env", source
        if config.provider_key_host_changed(provider, self.cfg):
            return "reenter", None
        return "absent", None

    def _provider_card(
        self,
        provider: config.CloudProvider,
        content: CloudContent | None,
        last_models: dict[str, str],
    ) -> dict[str, object]:
        """C5a: a provider's card for `/api/diagnostic`: its key's state (never the key), its
        data policy and its list's summary (the session's last reading, else the saved list,
        `cached_summary`): never a network call."""
        with self._catalog_lock:
            state = self._catalog_states.get(provider.id)
        error: Message | None = None
        if state is not None:
            fetched_at, count, stale, error = (
                state.fetched_at,
                len(state.models) if state.fetched_at is not None else None,
                state.stale,
                state.error,
            )
        else:
            summary = cached_summary(provider.id)
            fetched_at, count = summary if summary is not None else (None, None)
            ttl = timedelta(hours=self.cfg.cloud_catalog_ttl_hours)
            stale = fetched_at is None or not (timedelta(0) <= datetime.now(UTC) - fetched_at < ttl)
        key_state, source = self._key_state(provider, state)
        error_text = None
        if error is not None:
            error_text = mask_key(
                render(error, self.language()), config.provider_key(provider, self.cfg)
            )
        training = "unknown" if provider.aggregator else provider.training
        return {
            "id": provider.id,
            "name": provider.provider,
            "logo": PROVIDER_LOGOS.get(provider.id),
            "initials": _initials(provider.provider),
            "host": provider.host,
            "aggregator": provider.aggregator,
            "key_required": provider.key_required_for_catalog,
            "key_state": key_state,
            "key_source": source,
            "key_env": provider.key_env,
            "hosting_text": provider.hosting_text,
            "training": training,
            "training_text": content.training_text.get(training, training) if content else training,
            "notes_text": provider.notes_text,
            # E3: the data policy's fields, and the warning's rows from them (the card's list).
            **{name: getattr(provider, name) for name in config.POLICY_FIELDS},
            "policy_rows": (
                policy_rows(provider, training, False, content) if content is not None else None
            ),
            "count": count,
            "fetched_at": fetched_at.isoformat() if fetched_at is not None else None,
            "stale": stale,
            "error_text": error_text,
            "last_model": last_models.get(provider.id),
        }

    def _declared_warning(self, entry: CloudModel, content: CloudContent) -> dict[str, object]:
        """A declared model's warning; `catalog_text` when it has something to add (T10)."""
        notices = "".join(render(n, self.language()) for n in _catalog_notices(entry)).strip()
        warning = warning_fr(entry, content)
        return {**warning, "catalog_text": notices} if notices else warning

    def _card(self, provider: config.CloudProvider) -> dict[str, object]:
        return self._provider_card(
            provider, self._cloud_content(), config.load_config().cloud_last_models
        )

    def refresh_provider_catalog(self, provider_id: str, force: bool) -> dict[str, object]:
        """Intention `cloud_catalog_refresh` (C5a, F5, F6): the provider's list read
        (`refresh_catalog`: within `[cloud] catalog_ttl_hours`, the saved one without any
        call, unless `force`), kept for its card. A key the list needs and none found: no
        call, the saved list with the reason. Raises `UnknownProvider`."""
        provider = self._provider(provider_id)
        with self._catalog_lock:
            generation = self._key_generations.get(provider.id, 0)
        key = config.provider_key(provider, self.cfg)
        if provider.key_required_for_catalog and key is None:
            cached = cached_catalog(provider)
            failure = Message("models.cloud_catalog.key_missing", provider=provider.provider)
            state = CatalogState(
                provider.id,
                cached.fetched_at if cached else None,
                cached.models if cached else (),
                str(failure),
                True,
                cached.other_count if cached else 0,
                failure,
            )
        else:
            state = refresh_catalog(provider, key, force=force, transport=self.catalog_transport)
        with self._catalog_lock:
            if self._key_generations.get(provider.id, 0) == generation:
                self._catalog_states[provider.id] = state
        return {"provider": self._card(provider)}

    def _remembered(self, provider: config.CloudProvider) -> tuple[str | None, str | None]:
        """`(saved, last)`: the saved choice's model when it is of this provider, and the
        provider's last chosen model (`cloud_last_models`)."""
        saved = None
        if self._selected_catalog is not None and self._selected_catalog[0] == provider.id:
            saved = self._selected_catalog[1]
        elif self.selected_cloud:
            entry = self.cfg.cloud_model(self.selected_cloud)
            if entry is not None and entry.provider_id == provider.id:
                saved = entry.model
        return saved, config.load_config().cloud_last_models.get(provider.id)

    def provider_catalog(self, provider_id: str, model: str | None = None) -> dict[str, object]:
        """`GET /api/cloud/catalog/{provider}` (C5a): its card's menu, from the saved list
        only (no network call). `recommended`: its declared models `recommended = true`;
        `others`: its other declared models, then the list's (a declared one wins over the
        list's of the same name, decision 5; a disabled declaration hides it); a remembered
        model the list no longer holds comes last, `gone`. `model`: that model's detail
        instead. Raises `UnknownProvider`."""
        provider = self._provider(provider_id)
        if model is not None:
            return {"provider": provider.id, "model": self._model_detail(provider, model)}
        declared = [m for m in self.cfg.cloud_models[0] if m.provider_id == provider.id]
        hidden = {m.model for m in self.cfg.cloud_models_disabled if m.provider_id == provider.id}
        recommended = [_declared_option(m) for m in declared if m.recommended]
        others = [_declared_option(m) for m in declared if not m.recommended]
        names = {m.model for m in declared} | hidden
        state = cached_catalog(provider)
        rows = state.models if state is not None else ()
        others += [_listed_option(provider.id, r) for r in rows if r.id not in names]
        present = {str(o["id"]) for o in (*recommended, *others)}
        saved, last = self._remembered(provider)
        if state is not None:
            for name in dict.fromkeys(n for n in (saved, last) if n and n not in present):
                others.append(
                    {
                        "id": name,
                        "ref": None,
                        "label": name,
                        "window": None,
                        "tools": None,
                        "reasoning": None,
                        "price": None,
                        "publisher": None,
                        "declared": False,
                        "gone": True,
                        "gone_text": self._t(
                            "cloud.excluded"
                            if provider.catalog in ("openai", "gemini") and excluded_by_name(name)
                            else "cloud.gone",
                            model=name,
                            provider=provider.provider,
                        ),
                    }
                )
        first = next((str(o["id"]) for o in (*recommended, *others) if not o["gone"]), None)
        preselected = next((n for n in (saved, last) if n and n in present), first)
        return {
            "provider": provider.id,
            "fetched_at": state.fetched_at.isoformat()
            if state is not None and state.fetched_at
            else None,
            "count": len(rows) if state is not None else None,
            "recommended": recommended,
            "others": others,
            "saved": saved,
            "last_model": last,
            "preselected": preselected,
        }

    def _model_detail(self, provider: config.CloudProvider, model: str) -> dict[str, object]:
        """C5a: one model of a provider (`cloud_model_for`, no network call): its
        capabilities, price, why it cannot be chosen, its warning (with the notices of a
        catalog model: default settings, unknown price)."""
        try:
            entry = self.cfg.cloud_model_for(provider.id, model)
        except config.CloudChoiceRefused as refused:
            return {"id": model, "ref": None, "disabled_text": self._rendered(refused.message)}
        content = self._cloud_content()
        reason = self._cloud_refusal(entry, entry.id)
        price = price_line_fr(entry, self.language())
        warning: dict[str, object] | None = None
        if content is not None:
            notices = "".join(render(n, self.language()) for n in _catalog_notices(entry))
            warning = {**warning_fr(entry, content), "catalog_text": notices.strip() or None}
        return {
            "id": entry.model,
            "ref": entry.id,
            "label": entry.model,
            "window": entry.context,
            "tools": entry.tools,
            "reasoning": entry.reasoning is not None,
            "from_catalog": entry.from_catalog,
            "recommended": entry.recommended,
            "price_text": None if price is None else self._rendered(price),
            "price_unknown": entry.pricing is None,
            "disabled_text": None if reason is None else self._rendered(reason),
            "key_set": config.cloud_key(entry, self.cfg) is not None,
            "disclosure": disclosure(entry, content),
            "training_text": (
                content.training_text.get(entry.training, entry.training)
                if content
                else entry.training
            ),
            "test_hint_text": fill(content.test_hint_text, entry, content) if content else "",
            "warning": warning,
            "last_test": self._last_tests.get(entry.id),
        }

    def set_provider_key(self, provider_id: str, key: SecretStr) -> dict[str, object]:
        """Intention `set_provider_key` (C5a, AD-20): the key saved in the provider's slot
        with its host, by the single applier, then its list read again (`force`). The answer
        never carries the key. Raises `UnknownProvider`, `Refused`."""
        provider = self._provider(provider_id)
        if not key.get_secret_value().strip():
            raise Refused(self._t("cloud.key_empty"))
        key = SecretStr(key.get_secret_value().strip())
        effect = ApiKeySet(id=config.provider_key_slot(provider.id), host=provider.host, key=key)
        try:
            apply_setting(effect)
        except OSError as exc:
            raise Refused(
                self._t(
                    "cloud.key_not_saved",
                    path=config.api_keys_path(),
                    cause=exc.strerror or type(exc).__name__,
                )
            ) from None
        # Raised once the key is written: a reading begun before (former key) is outdated;
        # one begun after reads the new key.
        with self._catalog_lock:
            self._key_generations[provider.id] = self._key_generations.get(provider.id, 0) + 1
        card = self.refresh_provider_catalog(provider.id, force=True)["provider"]
        return {
            "key_set": True,
            "message_text": self._t("cloud.key_saved", provider=provider.provider),
            "provider": card,
        }

    def select_cloud(
        self,
        model_id: str,
        acknowledged: bool,
        *,
        hot: bool = False,
        provider: str | None = None,
        model: str | None = None,
    ) -> DiagnosticResult:
        """Intention `select_model{kind: cloud}` (AD-21): refused without the warning's
        confirmation or a usable key, nothing written then (`Refused`). Before any model is
        handed out, the caller boots it; after (`hot`), it is a hot switch (story 17). C3:
        `provider` and `model` name a model of a provider's list (`cloud_model_for`), refused
        with the reason when its last list read no longer holds it (CA4)."""
        with self._lock:
            reason: Any = None
            entry: CloudModel | None
            if provider and model:
                try:
                    entry = self.cfg.cloud_model_for(provider, model)
                except config.CloudChoiceRefused as refused:
                    entry, reason = None, refused.message
                model_id = entry.id if entry is not None else model
            else:
                entry = self.cfg.cloud_model(model_id)
            if entry is not None and not acknowledged:
                raise Refused(self._t("cloud.unacknowledged"))
            reason = reason or self._cloud_refusal(entry, model_id)
            if entry is None or reason is not None:
                raise Refused(self._t("cloud.choice_refused", reason=reason))
            previous = self.last_result or DiagnosticResult(ready=False)
            if hot:
                self.last_result = DiagnosticResult(
                    ready=previous.ready,
                    blocking_checks=previous.blocking_checks,
                    candidates=previous.candidates,
                    cloud_model=entry,
                    hot=True,
                )
                return self.last_result
            self.selected_cloud, self.selected_model_path, self.selected_server = (
                entry.id,
                None,
                None,
            )
            saved = self._save_choice("cloud", entry.id, entry)
            self._selected_catalog = (
                (entry.provider_id, entry.model)
                if entry.from_catalog and entry.provider_id
                else None
            )
            label = _m("model.cloud_label", model=entry.model, provider=entry.provider)
            self.handed_out = True
            self._emit_check("model", "ok", self._t("cloud.retained", label=label), blocking=False)
            self.last_result = DiagnosticResult(
                ready=True,
                candidates=previous.candidates,
                saved=saved,
                cloud_model=entry,
                message_text=self._t(
                    "cloud.chosen",
                    label=label,
                    not_saved=_cat(
                        "" if saved else _m("cloud.not_saved"), *_catalog_notices(entry)
                    ),
                ),
            )
            return self.last_result

    def set_api_key(self, model_id: str, key: SecretStr) -> dict[str, object]:
        """Intention `set_api_key` (AD-20): saved with the host declared now, by the single
        applier. The answer never carries what it received (AD-15)."""
        entry = self.cfg.cloud_model(model_id)
        if entry is None:
            raise Refused(self._t("cloud.key_undeclared", id=model_id))
        if not key.get_secret_value().strip():
            raise Refused(self._t("cloud.key_empty"))
        key = SecretStr(key.get_secret_value().strip())
        effect = ApiKeySet(id=entry.id, host=entry.host, key=key)
        try:
            apply_setting(effect)
        except OSError as exc:
            raise Refused(
                self._t(
                    "cloud.key_not_saved",
                    path=config.api_keys_path(),
                    cause=exc.strerror or type(exc).__name__,
                )
            ) from None
        return {
            "key_set": True,
            "message_text": self._t("cloud.key_saved", provider=entry.provider),
        }

    def test_cloud_model(self, model_id: str) -> dict[str, object]:
        """Intention `test_cloud_model` (AD-21): the fixed prompt and tool of `content/`, the
        model's real body, two calls at most, scope `diag`, `origin = model`. Emits the
        `model_call_*` events, then `diagnostic_check{check: cloud_test}`. Never trains the
        estimate ratio (the application session's own)."""
        entry = self.cfg.cloud_model(model_id)
        reason = self._cloud_refusal(entry, model_id)
        content = self._cloud_content()
        if entry is None or reason is not None:
            raise Refused(self._t("cloud.test_refused", reason=reason))
        if content is None:
            raise Refused(self._t("cloud.test_impossible"))
        key = config.cloud_key(entry)
        assert key is not None
        with self._lock:
            self._tests += 1
            n = self._tests
        test = content.test
        messages: list[dict[str, Any]] = [
            {"role": "user", "content": [Part(SegmentKind.USER_MESSAGE, test.prompt)]}
        ]
        tools = (
            [
                {
                    "type": "function",
                    "function": {
                        "name": test.tool.name,
                        "description": test.tool.description,
                        "parameters": {"type": "object", "properties": {}},
                    },
                }
            ]
            if entry.tools
            else None
        )
        engine = self._cloud_factory(entry, key)
        answer, tool_call, tps = "", None, None
        try:
            for k in (1, 2):
                step_id = f"diag.{n}.s{k}"
                scope = {
                    "turn_id": None,
                    "context_id": "diag",
                    "call_id": f"diag.{n}.c{k}",
                    "step_id": step_id,
                    "component": "core.model",
                    "origin": "model",
                }
                with scoped(**scope):
                    rendered = render_chat_body(
                        messages,
                        tools,
                        call_id=scope["call_id"],
                        fields=chat_fields(entry, entry.reserve),
                        markers=self.cfg.cloud_markers,
                        estimate=lambda t: config.estimate_tokens(t, self.cfg.chars_per_token),
                        provider_label_text=content.provider_segment_text,
                        lang=self.language(),
                        api=entry.api,
                    )
                    out = run_call(
                        engine,
                        ChatBody(rendered.body.encode("utf-8")),
                        CancelToken(),
                        phase_label=self._t(
                            "cloud.test_phase", model=entry.model, provider=entry.provider
                        ),
                        estimated_prompt=rendered.raw_total,
                        chars_per_token=self.cfg.chars_per_token,
                        call_id=lambda i, s=step_id: tool_call_id(s, i),
                        eur_per_usd=self.cfg.eur_per_usd,
                        lang=self.language(),
                        max_session_usd=self.cfg.max_session_usd,
                    )
                tps = out.output_tps if out.output_tps is not None else tps
                if k == 1 and out.calls and all("id" in c for c in out.calls):
                    call = out.calls[0]
                    tool_call = {"name": call["name"], "arguments": call["arguments"]}
                    assistant: dict[str, Any] = {"role": "assistant"}
                    if out.text:
                        assistant["content"] = [Part(SegmentKind.ASSISTANT_TURN, out.text)]
                    replayed: dict[str, Any] = {
                        "id": call["id"],
                        "type": "function",
                        "function": {"name": call["name"], "arguments": call["arguments"]},
                    }
                    if call.get("extra_content"):  # Gemini 3.x: its thought signature
                        replayed["extra_content"] = call["extra_content"]
                    assistant["tool_calls"] = [replayed]
                    # Native providers 3/5, 4/5: the reasoning blocks received go back verbatim
                    # (an entry that always reasons gets `on` here: a `tool_use` without its
                    # signed block is a 400).
                    reasoning = entry.reasoning
                    if reasoning is not None and reasoning.resend and out.thinking_blocks:
                        assistant[reasoning.format] = list(out.thinking_blocks)
                    reply = [Part(SegmentKind.TOOL_RESULT, test.tool_reply)]
                    messages += [
                        assistant,
                        {"role": "tool", "tool_call_id": call["id"], "content": reply},
                    ]
                    continue
                answer = out.text or out.reasoning
                break
        except ProviderError as error:
            # The provider's texts: `Message`s (or a third party's text), in the language.
            self._emit_test(
                entry,
                "fail",
                self._t("cloud.test_failed", message=error.message_text),
                list(error.hints_text),
            )
            return {"ok": False, "message_text": self._rendered(error.message_text)}
        finally:
            engine.close()
        rate = _m("cloud.test_rate", tps=tps) if tps is not None else ""
        if entry.tools and tool_call is None:
            message = self._t("cloud.test_no_tool", provider=entry.provider, rate=rate)
            status = "warn"
        else:
            called = _m("cloud.test_tool_called", name=tool_call["name"]) if tool_call else ""
            message = self._t("cloud.test_ok", provider=entry.provider, rate=rate, called=called)
            status = "ok"
        self._emit_test(entry, status, message, [], answer=answer, tool_call=tool_call, tps=tps)
        return {"ok": status == "ok", "message_text": message}

    def _emit_test(
        self,
        entry: CloudModel,
        status: str,
        message_text: str,
        hints_text: list[str],
        *,
        answer: str | None = None,
        tool_call: dict[str, object] | None = None,
        tps: int | None = None,
    ) -> None:
        # The provider's hints (`Message`s or plain texts), one after the other.
        hints = Lazy(lambda lang: " ".join(render(h, lang) for h in hints_text))
        payload: dict[str, object] = {
            "check": "cloud_test",
            "status": status,
            "message_text": message_text,
            "action_text": self._t(Message("common.verbatim", text=hints)) if hints_text else None,
            "blocking": False,
            "model_id": entry.id,
            "answer": answer,
            "tool_call": tool_call,
            "output_tps": tps,
        }
        self._last_tests[entry.id] = payload
        get_journal().emit("diagnostic_check", payload)

    def run(self) -> DiagnosticResult:
        """Run every diagnostic check once: memory, port, model, network. E2: a saved choice
        taken back without probing any file (`_resume_saved`) is returned at once; the
        search, its probes and the network check are then `finish_launch`'s, after the
        boot. Otherwise the probes come before the decision, as before E2."""
        try:
            self.check_memory()
            self.check_port()
            resumed = self._resume_saved()
            if resumed is not None:
                return resumed
            model_result = self.check_model()
            self.check_network()
            return model_result
        except Exception as exc:  # noqa: BLE001 - AD-16: never let the thread die silently
            return self._handle_unexpected(exc)

    def _resume_saved(self) -> DiagnosticResult | None:
        """E2: the saved choice, handed out without probing any file, or `None` when it needs
        the full search (first launch, no choice, a file to probe, a model no longer served
        or a cloud model refused): `check_model` then decides, as before. A cloud model is
        taken back without any discovery nor request (AD-21); a file only when measured by
        the current probe and without remembered failure; a served model when a discovery
        without probe (the servers' local lists) still serves it."""
        with self._lock:
            try:
                resumed = self._resume_saved_locked()
            except Exception as exc:  # noqa: BLE001 - AD-16: the full search decides then
                self._handle_unexpected(exc, keep=True)
                return None
            self.searching = resumed is not None
            return resumed

    def _resume_saved_locked(self) -> DiagnosticResult | None:
        if self.selected_cloud:
            entry, reason = self._saved_cloud()
            if entry is None or reason is not None:
                return None
            self._emit_cloud_warnings()
            return self._hand_out_cloud(entry, [])
        saved = self.selected_model_path
        if saved:
            if not probe.measured(saved) or probe.failed_entry(saved) is not None:
                return None  # `measured` says the file is there, unchanged
            candidates = self._discover(saved, probe_only=set())
            chosen = _usable(candidates, saved)
            if chosen is None:  # a specialized model, say
                return None
            self._emit_cloud_warnings()
            return self._hand_out(chosen, candidates)
        if self.selected_server:
            candidates = self._discover(None, probe_only=set())
            served = _served(candidates, self.selected_server)  # never a specialized one
            if served is None:
                return None
            self._emit_cloud_warnings()
            return self._hand_out_server(served, candidates, _m("model.previous_launch"))
        return None

    def finish_launch(self) -> None:
        """E2: after `run` took a saved choice back and the boot began, the full search: the
        discovery, the probes still needed (`diagnostic_progress` as at the launch), then the
        network check. The probes run without the session's lock, so a choice made meanwhile
        (`select_*`, `search_more`) never waits for them; the lock only publishes the
        candidates, without changing what is ready, handed out or blocking (as
        `search_more`). Nothing to do after a launch whose model check already searched."""
        if not self.searching:
            return
        boot, self._launch_boot = self._launch_boot, None
        if hasattr(boot, "result"):  # E2 (review): no probe beside a local model loading
            try:
                boot.result()
            except Exception:  # noqa: BLE001, S110 - the load's own error, traced by its session
                pass
        total = 0
        self._background.on = True
        try:
            total = self._search_in_background()
        except Exception as exc:  # noqa: BLE001 - AD-16: the model handed out stays
            with self._lock:
                self.searching = False
            self._handle_unexpected(exc, keep=True)
        finally:
            self._background.on = False
        # The last progress once published: the page reads the candidates again (E2).
        self._emit_progress(total, total, True)
        try:
            self.check_network()
        except Exception as exc:  # noqa: BLE001 - AD-16: never let the thread die silently
            self._handle_unexpected(exc, keep=True)

    def _search_in_background(self) -> int:
        """E2: `finish_launch`'s search; the number of files probed."""
        with self._lock:
            extended, saved = self._extended, self.selected_model_path
        planned: list[tuple[discovery.ModelCandidate, list[discovery.ModelCandidate]]] = []
        candidates = self._discover(saved, plan_only=planned)
        total = len(planned)
        if total:
            self._emit_progress(0, total, True)
        for done, (candidate, siblings) in enumerate(planned, start=1):
            # A file chosen meanwhile is probed by its own path too (`probe_path`, on the
            # application session's worker): probed twice then, which is acceptable; the
            # publication below never lets the slower outcome mark it incompatible wrongly.
            self._probe_one(candidate, siblings)
            if done < total:  # the last one once published
                self._emit_progress(done, total, True)
        probed = {candidate.path for candidate, _ in planned}
        with self._lock:
            previous = self.last_result or DiagnosticResult(ready=False)
            self.last_result = replace(
                previous,
                candidates=self._merged(candidates, previous.candidates, probed, extended),
            )
            self.searching = False
        return total

    def _merged(
        self,
        candidates: list[discovery.ModelCandidate],
        listed: list[discovery.ModelCandidate],
        probed: set[str | None],
        extended: bool,
    ) -> list[discovery.ModelCandidate]:
        """E2: the background search's candidates, with what happened meanwhile: a failure a
        choice's own probe found (as `search_more`), a success that wins over this search's
        failure of the same file, and the files `search_more` added after it began."""
        known = {c.path: c for c in listed if c.status == "incompatible" and c.path}
        for candidate in candidates:
            path = candidate.path
            if not path:
                continue
            if candidate.status == "found" and path in known and not probe.measured(path):
                candidate.status, candidate.reason = "incompatible", known[path].reason
            elif candidate.status == "incompatible" and path in probed and probe.measured(path):
                entry = probe.probed_entry(path) or {}
                candidate.status, candidate.reason = "found", None
                candidate.architecture = entry.get("architecture")
                candidate.size_label = entry.get("size_label")
        if self._extended and not extended:
            seen = {(c.source, c.path, c.ref) for c in candidates}
            candidates += [c for c in listed if (c.source, c.path, c.ref) not in seen]
        return candidates


def launch_page(result: DiagnosticResult) -> str:
    """AD-21, step 2: the main page when the launch is ready and nothing blocks, else the
    diagnostic."""
    return "/" if result.ready and not result.blocking_checks else "/diagnostic"


def _loaded(app_session: Any) -> Callable[[], bool]:
    """Whether `app_session` has a model loaded now (a double without the property: yes)."""
    return lambda: bool(getattr(app_session, "model_loaded", True))


def _name(result: DiagnosticResult, path: str | None) -> str | None:
    """The readable name discovery gave `path` (an Ollama `model:tag`), if listed."""
    return next((c.name for c in result.candidates if path and c.path == path), None)


def _served(
    candidates: list[discovery.ModelCandidate], ref: str
) -> discovery.ModelCandidate | None:
    """The served model `ref`, if a server serves it now and HarnessLab can use it."""
    return next((c for c in candidates if c.ref == ref and c.status == "server"), None)


def _specialized_role(path: str) -> SpecializedRole | None:
    """Lot 5c-1: the GGUF's header carries `{arch}.pooling_type` above 0, the mark of an
    embedding or reranking model; E1: or an encoder architecture (`specialized_role`). Only
    the header's head is read, up to the tokenizer's keys (R1: the whole header, its
    vocabulary, is the model table's, read in the background)."""
    head = gguf_meta.try_read_metadata(path, stop_at="tokenizer.")
    arch = head.get("general.architecture") if head else None
    if not isinstance(arch, str) or not arch:
        return None
    return specialized_role(arch, pooling_of(head.get(f"{arch}.pooling_type")))


def _usable(
    candidates: list[discovery.ModelCandidate], path: str
) -> discovery.ModelCandidate | None:
    return next((c for c in candidates if c.path == path and c.status == "found"), None)


def _normalize(path: str) -> str:
    """A pasted path: surrounding quotes (Windows « Copier en tant que chemin d'accès »),
    `~`, relative. `absolute()`, not `resolve()`: a resolved symlink or junction (e.g. an
    OLLAMA_MODELS link) would no longer match the discovered candidate's path."""
    return str(Path(path.strip().strip('"').strip("'")).expanduser().absolute())
