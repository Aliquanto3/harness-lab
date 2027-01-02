"""L3: which model the sub-agent runs on (AD-8, AD-11): the main agent's (default), a declared
cloud model, or a local one while the main agent is a cloud model.

`SubagentModel` is a part of `AppSession` (all its state is the session's). The choice is made
in `idle` only; a cloud model needs its warning confirmed in the session. A target that cannot
be called fails the delegation with its reason: never another model in its place. A local model
chosen for the sub-agent never turns into the main agent's cloud model by itself.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from concurrent.futures import Future
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from harness_lab import config
from harness_lab.cloud import price_fr
from harness_lab.messages import Message, sentence
from harness_lab.models import probe as probe_module
from harness_lab.models.capabilities import Capabilities, cloud_capabilities
from harness_lab.models.engine import CancelToken
from harness_lab.models.load_registry import ModelChoice
from harness_lab.session.effects import SettingWrite, apply_setting
from harness_lab.session.llm_witness import LabModel
from harness_lab.session.refused import SendRefused
from harness_lab.session.targets import ACTIVE, ModelTarget, parse_target
from harness_lab.trace.catalog import ActiveModel
from harness_lab.trace.scope import scoped

logger = logging.getLogger(__name__)

WHY = "session.targets.unavailable"


@dataclass(frozen=True)
class LocalModel:
    """A local model opened: the active one being installed, or the sub-agent's own."""

    choice: ModelChoice
    engine: Any
    caps: Capabilities
    meta: Any
    window: int
    window_source: str
    labels: Any
    base: int | None = None  # HarnessLab's RSS before its engine (story 24)

    @property
    def target_id(self) -> str:
        return f"local:{self.choice.ref}"

    def lab(self) -> LabModel:
        """What `_call_model` calls in place of the active model."""
        served = self.choice.kind == "server"
        return LabModel(self.engine, self.caps, None, self.window, served)


class TargetRefused(SendRefused):
    """A target that cannot be chosen now; `reason` is its code, for the page."""

    @property
    def reason(self) -> str:
        key = getattr(self.reason_text, "key", "")
        if key.startswith(f"{WHY}."):
            return key.rsplit(".", 1)[1]
        return "memory" if key.startswith("models.load_registry.") else "unavailable"


class SubagentModel:
    def _init_subagent_model(self) -> None:
        # What `settings.json`, else `harness-lab.toml`, says: the target a reset goes back to.
        self._subagent_setting = self.cfg.subagent_model
        self._subagent_target: ModelTarget = self._read_target(self._subagent_setting)
        # The cloud models whose warning was confirmed in this session, by id.
        self._cloud_confirmed: set[str] = set()
        self._local_target: LocalModel | None = None  # the sub-agent's own, when loaded
        self._subagent_note: Message | None = None  # what the session did to the choice itself
        # The local model chosen, set aside while the main agent is a local one (`_back_to_same`).
        self._subagent_aside: ModelTarget | None = None
        self._targets_shown: list[tuple[str, bool]] | None = None  # `targets_changed`
        # Bound to the diagnostic by `create_app`: this workstation's models, and its probe.
        self.local_candidates: Callable[[], list[Any]] = lambda: []
        self.probe_local: Callable[..., str | None] | None = None

    # ---------- reading the target ----------

    def _read_target(self, target_id: str) -> ModelTarget:
        """`parse_target`, an unknown id kept as a target without model (reason `unknown`):
        a setting that became invalid never turns into another model."""
        try:
            return parse_target(self.cfg, target_id)
        except ValueError:
            return ModelTarget(target_id, "cloud")

    def _subagent_now(self) -> ModelTarget:
        """The sub-agent's target, a cloud one read again: its provider's list, its price or
        its declaration may have changed since it was chosen."""
        target = self._subagent_target
        return self._read_target(target.target_id) if target.kind == "cloud" else target

    def confirm_cloud(self, model_id: str) -> None:
        """The cloud warning of `model_id` was confirmed in this session (FR-43)."""
        with self._lock:
            self._cloud_confirmed.add(model_id)

    def _loaded_local(self, target: ModelTarget) -> LocalModel | None:
        """The local model of `target`, when it is the one loaded."""
        local = self._local_target
        same = local is not None and target.kind == "local" and local.target_id == target.target_id
        return local if same else None

    def _local_unavailable(self, target: ModelTarget) -> Message | None:
        """Why the local `target` cannot be called now; `None` once loaded."""
        if self._loaded_local(target) is not None:
            return None
        if self._engine is not None and self._cloud is None:
            return Message(f"{WHY}.two_local")
        return Message(f"{WHY}.not_loaded", model=self._local_choice(target).label)

    def _subagent_unavailable(
        self, target: ModelTarget, tools: tuple[str, ...], *, confirmed: bool = False
    ) -> Message | None:
        """Why a sub-agent with `tools` cannot run on `target` now, else `None`: what
        `_target_available` says, then what depends on this use."""
        available, reason = self._target_available(target)
        if not available:
            return reason
        entry, local = target.entry, self._loaded_local(target)
        if target.kind == "active" or (entry is None and local is None):
            return None
        caps = cloud_capabilities(entry) if entry is not None else local.caps
        if tools and not caps.tool_call_parser:
            label = entry.model if entry is not None else local.choice.label
            return Message(f"{WHY}.no_tools", model=label)
        if entry is None or confirmed or self._is_active(target):
            return None
        if entry.id not in self._cloud_confirmed:
            return Message(f"{WHY}.unconfirmed", model=entry.model)
        return None

    def _subagent_known_tools(self) -> tuple[str, ...]:
        """`[subagent] tools` it may receive, enabled or not (never a meta-tool of the harness):
        a model is chosen for them all."""
        return tuple(
            n
            for n in self.cfg.subagent_tools
            if (spec := self._registry.get(n)) is not None and spec.source != "harness"
        )

    # ---------- local models ----------

    def _local_choices(self) -> list[ModelChoice]:
        """The local models of this workstation usable now, the starter's first."""
        choices = []
        for found in self.local_candidates():
            if found.status == "found" and found.path:
                choices.append(ModelChoice("file", found.path, name=found.name))
            elif found.status == "server" and found.ref:
                choices.append(ModelChoice.served(found))
        starter = config.starter_key(self.cfg.starter_model)
        return sorted(
            choices, key=lambda c: not starter or starter not in config.starter_key(c.label)
        )

    def _local_choice(self, target: ModelTarget) -> ModelChoice:
        """The model `target` names: a listed one, else the file of that path."""
        ref = target.target_id.partition(":")[2]
        listed = next((c for c in self._local_choices() if c.ref == ref), None)
        if listed is not None:
            return listed
        # Its server stopped: « qwen2.5:3b », never cut at the dot as a file's name is.
        served = ref.partition("/")[2] if ref.startswith("ollama/") else None
        return ModelChoice("file", ref, name=served)

    def _local_refusal(self, choice: ModelChoice, rss: int | None = None) -> Message | str | None:
        """Why `choice` cannot be loaded for the sub-agent now, the budget's refusal in
        figures; `None` when it can. `rss`: HarnessLab's memory, read once for a list."""
        if self._engine is None:
            return Message("session.availability.no_model")
        if self._cloud is None:
            return Message(f"{WHY}.two_local")
        local = self._local_target
        if (local is not None and choice.same_as(local.choice)) or not self._checked(choice):
            return None
        cost = self._cost(choice)
        fit = self._vram_fit(choice, cost, fresh=rss is None)
        return self._load_registry.check(choice.label, cost, vram=fit, rss=rss)

    def _unload_local(self) -> bool:
        """The sub-agent's own local model closed and out of the registry (AD-8), the cloud
        model named there again. Takes no lock (a caller may hold `_lock`), never raises.
        Returns whether there was one."""
        local, self._local_target = self._local_target, None
        if local is None:
            return False
        try:
            local.engine.close()
        except Exception:  # noqa: BLE001 - AD-16: the change that asked for it goes on
            logger.warning("%s: engine not closed", local.target_id)
        self._load_registry.release()
        if self._active is not None:
            self._load_registry.grant(self._active.label, 0, in_process=False)
        return True

    # ---------- what the brick, the schema and the trace say ----------

    def _subagent_targets(self) -> list[dict[str, Any]]:
        """`BrickState.target_choices`: each model the sub-agent may take, with why not. A
        cloud model not confirmed yet is available: its warning opens when it is chosen."""
        active = self.active_model() or {}
        ready, reason = self._target_available(ACTIVE)
        rows = [
            {
                "target_id": ACTIVE.target_id,
                "label_text": Message("session.subagent.same"),
                "hosting": active.get("hosting", "local"),
                "available": ready,
                "reason_text": reason,
                "price_text": self._price_text(self._cloud),
            }
        ]
        current, tools = self._subagent_now(), self._subagent_known_tools()
        targets = [ModelTarget(f"cloud:{m.id}", "cloud", m) for m in self.cfg.cloud_models[0]]
        if current.kind == "cloud" and all(t.target_id != current.target_id for t in targets):
            targets.append(current)
        for target in targets:
            entry = target.entry
            reason = self._subagent_unavailable(target, tools, confirmed=True)
            rows.append(
                {
                    "target_id": target.target_id,
                    "label_text": f"{entry.model} ({entry.provider})"
                    if entry
                    else target.target_id,
                    "hosting": "network",
                    "available": reason is None,
                    "reason_text": reason,
                    "price_text": self._price_text(entry),
                }
            )
        choices = self._local_choices()
        if current.kind == "local" and all(f"local:{c.ref}" != current.target_id for c in choices):
            choices.append(self._local_choice(current))
        rss = self._rss_now() if choices and self._cloud is not None else None
        for choice in choices:
            if choice.same_as(self._active):
                continue  # « même modèle »
            reason = self._local_refusal(choice, rss)
            rows.append(
                {
                    "target_id": f"local:{choice.ref}",
                    "label_text": choice.label,
                    "hosting": "local",
                    "available": reason is None,
                    "reason_text": reason,
                    "price_text": None,
                }
            )
        return rows

    def _price_text(self, entry: Any) -> str | None:
        return price_fr(entry, self._language) if entry is not None else None

    def _subagent_choice_card(self) -> dict[str, Any]:
        """The brick's choice: the models, the chosen one, and why a delegation would fail (or
        why the session went back to the main agent's model, or could not load it again)."""
        rows, target = self._subagent_targets(), self._subagent_now()
        self._targets_shown = [(r["target_id"], r["available"]) for r in rows]
        note = self._subagent_note
        if target.kind != "active":
            reason = self._subagent_unavailable(target, self._subagent_known_tools())
            kept = target.kind == "local" and reason is not None and note is not None
            note = note if kept else reason  # `former_failed` says more than « not loaded »
        return {"target_choices": rows, "target_id": target.target_id, "note_text": note}

    def targets_changed(self) -> None:
        """A key, a price, a provider's list or this workstation's models may have changed:
        the brick is sent again when a choice appeared, left, or changed availability."""
        if "subagent" not in self._bricks or self._targets_shown is None:
            return
        rows = self._subagent_targets()
        if [(r["target_id"], r["available"]) for r in rows] != self._targets_shown:
            self._emit_bricks()
            self._emit_architecture()

    def subagent_model(self, target: ModelTarget | None = None) -> dict[str, Any] | None:
        """AD-12: the sub-agent's own model (`subagent_started.model`, an agent cases' run),
        even when it cannot be called; `None`: the main agent's."""
        target = target or self._subagent_now()
        if target.kind == "active":
            return None
        if target.kind == "local":
            return self._model_payload(self._local_choice(target))
        if target.entry is not None:
            return self._target_model(target).model_dump()
        ref = target.target_id.removeprefix("cloud:")
        return ActiveModel(id=ref, label=ref, hosting="network", kind="cloud", ref=ref).model_dump()

    def _subagent_node(self) -> dict[str, Any]:
        """What the schema's `core.model_sub` takes from its own model; `{}`: the main one."""
        target = self._subagent_now()
        model = self.subagent_model(target)
        if model is None:
            return {}
        node: dict[str, Any] = {"model": model["label"], "hosting": model["hosting"]}
        if model["hosting"] == "network":
            node["provider"] = model["provider"]
        elif model["kind"] == "server":
            node |= {
                "process": "external",
                "provider": model["provider"],
                "server_url": model["server_url"],
            }
        reason = self._subagent_unavailable(target, self._subagent_known_tools())
        return node | ({"available": False, "reason_text": reason} if reason else {})

    # ---------- choosing ----------

    def set_subagent_model(
        self, target_id: str, confirmed: bool = False
    ) -> tuple[Message, Future[str] | None]:
        """Intention `subagent_model`, class (b): `KeyError` for an unknown target,
        `SendRefused` outside `idle`, `TargetRefused` with its reason when it cannot be called
        (nothing changed then). A local model is loaded first, on the worker. Returns the
        answer and the load's future (`None`: nothing loads)."""
        try:
            target = parse_target(self.cfg, target_id)
        except ValueError:
            raise KeyError(target_id) from None
        named = None
        if target.kind == "local":
            choice = self._local_choice(target)
            if choice.same_as(self._active):
                # One local model at a time: it is the main agent's. Kept as the local choice it
                # is, set aside: never the main agent's cloud model later.
                named, target = target, ACTIVE
            elif all(c.ref != choice.ref for c in self._local_choices()):
                raise KeyError(target_id)
            else:
                return self._start_local(target, choice, save=True)
        with self._lock:
            if self.state != "idle":
                raise SendRefused(self._refusal_reason())
        reason = self._subagent_unavailable(
            target, self._subagent_known_tools(), confirmed=confirmed
        )
        if reason is not None and target.kind != "active":
            raise TargetRefused(reason)
        with self._lock:
            if self.state != "idle":
                raise SendRefused(self._refusal_reason())
            if target.entry is not None and confirmed:
                self._cloud_confirmed.add(target.entry.id)
            if named is None:
                self._take_target(target)
            else:
                self._back_to_same(named)
            unloaded = self._unload_local()
        notice = self._save_subagent(named or target)
        self._subagent_changed(unloaded)
        return notice or self._chosen_text(target), None

    def _take_target(self, target: ModelTarget, note: Message | None = None) -> None:
        """Under `_lock`: `target` is the sub-agent's from now on, nothing set aside."""
        self._subagent_target, self._subagent_note = target, note
        self._subagent_aside = None

    def _chosen_text(self, target: ModelTarget) -> Message:
        if target.kind == "active":
            return Message("session.subagent.chosen_same")
        label = target.entry.model if target.entry else self._local_choice(target).label
        return Message("session.subagent.chosen", label=label)

    def _subagent_changed(self, unloaded: bool) -> None:
        self._emit_bricks()
        self._emit_architecture()
        if unloaded:
            self._retry_components()  # memory was freed

    def _save_subagent(self, target: ModelTarget) -> Message | None:
        """AD-20: `subagent.model` in `settings.json`, by the single applier, the other keys of
        `subagent` kept. Returns the notice when it could not be written."""
        value = "same" if target.kind == "active" else target.target_id
        try:
            apply_setting(SettingWrite(key="subagent", value={"model": value}, merge=True))
        except Exception as exc:  # noqa: BLE001 - AD-16: the choice made stays made
            notice = Message("session.settings.subagent_not_saved")
            self._error(Message("session.settings.unwritable"), exc, notice)
            return notice
        self._subagent_setting = target.target_id
        return None

    # ---------- loading the sub-agent's own local model ----------

    def _start_local(
        self, target: ModelTarget, choice: ModelChoice, *, save: bool
    ) -> tuple[Message, Future[str] | None]:
        """In `idle`: the budget checked (its refusal in figures), then the load handed to the
        worker, in `model_load`."""
        with self._lock:
            if self.state != "idle":
                raise SendRefused(self._refusal_reason())
        refusal = self._local_refusal(choice)
        if refusal is not None:
            raise TargetRefused(refusal)
        if self._loaded_local(target) is not None:  # loaded already: only the choice changes
            with self._lock:
                self._take_target(target)
            notice = self._save_subagent(target) if save else None
            self._subagent_changed(False)
            return notice or self._chosen_text(target), None
        with self._lock:
            if self.state != "idle":
                raise SendRefused(self._refusal_reason())
            self.state, self.reason_text = "model_load", self._load_reason(choice)
            self._load_cancel = CancelToken()
        self._emit_state()
        future = self._executor.submit(self._run_local_load, target, choice, save)
        return Message("session.load.loading", label=choice.label), future

    def _run_local_load(self, target: ModelTarget, choice: ModelChoice, save: bool) -> str:
        try:
            return self._load_local(target, choice, save)
        finally:
            with self._lock:
                self._load_cancel = None
            self._set_state("idle", None)
            self._subagent_changed(True)

    def _load_local(self, target: ModelTarget, choice: ModelChoice, save: bool) -> str:
        """On the worker, in `model_load`: releases the sub-agent's former local model, probes
        a file never measured, checks the budget again, loads `choice` in the generative slot.
        Its `model_load_*` bear the brick `subagent`. The main agent's model never moves. On a
        failure or « Arrêter », the former local model is loaded again (`_former_back`). Returns
        `ok`, `restored`, `cancelled` or `error`; never raises."""
        started, journal = time.monotonic(), self._journal()
        model = self._model_payload(choice)
        scope = {"turn_id": None, "step_id": None, "call_id": None, "context_id": None}
        scope |= {"brick": "subagent", "component": "core.model_sub"}
        with self._lock:
            cancel = self._load_cancel or CancelToken()
        status, reason, memory = "error", None, None
        former = self._local_target
        rss_before = self._rss_now()
        with scoped(**scope):
            journal.emit(
                "model_load_started", {"model": model, "phase_label": self._load_reason(choice)}
            )
            try:
                self._unload_local()
                if self._open_for_subagent(target, choice, cancel):
                    status = "ok"
                    memory = self._loaded_memory(choice, rss_before, None)
                    reason = self._save_subagent(target) if save else None
                else:
                    status = "cancelled"
                    reason = Message("session.subagent.load_stopped", label=choice.label)
            except Exception as exc:  # noqa: BLE001 - AD-16: the main agent goes on
                reason = getattr(exc, "reason_text", None) or str(exc) or type(exc).__name__
                self._error(
                    Message("session.subagent.load_failed", label=choice.label),
                    getattr(exc, "detail", None) or reason,
                    Message("session.subagent.load_failed_effect"),
                )
            finally:
                self._vram_pending = None
                # Without tool calls, the model loads: it suits the main agent, the Models page
                # has no failure to show.
                if getattr(reason, "key", "") != f"{WHY}.no_tools":
                    self._note_load_outcome(model, status, reason)
                if status != "ok" and former is not None:
                    status, reason = self._former_back(former.choice, choice, status, reason)
                journal.emit(
                    "model_load_ended",
                    {
                        "model": model,
                        "status": status,
                        "duration_ms": round((time.monotonic() - started) * 1000),
                        "reason_text": reason,
                    }
                    | ({"memory": memory} if memory is not None else {}),
                )
        return status

    def _former_back(
        self, former: ModelChoice, choice: ModelChoice, status: str, reason: Any
    ) -> tuple[str, Any]:
        """`choice` did not load (`status`, `reason`), `former`, released for it, was the
        sub-agent's: loaded again within the budget, else it stays the target, not loaded: the
        brick says why and a delegation fails, since « même modèle » would send to the main
        agent's cloud model what the learner kept on this workstation. « Arrêter » does not stop
        it. Returns the load's status and reason; never raises."""
        with self._lock:
            self._load_cancel = None
        target = ModelTarget(f"local:{former.ref}", "local")
        try:
            self._open_for_subagent(target, former, CancelToken())
        except Exception as exc:  # noqa: BLE001 - AD-16: the main agent goes on
            cause = getattr(exc, "reason_text", None) or str(exc) or type(exc).__name__
            kept = Message(
                "session.subagent.former_failed", label=former.label, cause=sentence(cause)
            )
            with self._lock:
                self._take_target(target, kept)
            return status, kept
        finally:
            self._vram_pending = None
        if status == "cancelled":
            return status, Message("session.subagent.stopped_restored", label=former.label)
        return "restored", Message(
            "session.subagent.restored",
            label=choice.label,
            cause=sentence(reason),
            previous=former.label,
        )

    def _open_for_subagent(
        self, target: ModelTarget, choice: ModelChoice, cancel: CancelToken
    ) -> bool:
        """`False` once « Arrêter » was asked. Raises `SendRefused` (budget, probe, tools) or
        the loader's own error, nothing loaded then."""
        probe = self.probe_local
        if choice.kind == "file" and probe is not None and not probe_module.measured(choice.ref):
            why = probe(choice.ref, cancel)
            if cancel.cancelled:
                return False
            if why is not None:
                raise SendRefused(why)
        cost = self._cost(choice)
        fit = self._vram_fit(choice, cost) if self._checked(choice) else None
        self._vram_pending = (choice.ref, None, fit) if fit and fit.fits else None
        if self._checked(choice):
            if not self._vram_pending:
                self._load_registry.make_room(cost)  # the LLM workshop's models leave first
            refusal = self._load_registry.check(choice.label, cost, vram=fit)
            if refusal is not None:
                raise SendRefused(refusal)
        if cancel.cancelled:
            return False
        local = self._open_local(choice, self.configured_window)
        if self._subagent_known_tools() and not local.caps.tool_call_parser:
            local.engine.close()
            raise SendRefused(Message(f"{WHY}.no_tools", model=choice.label))
        with self._lock:  # past this point « Arrêter » acts on this load no longer
            self._load_cancel = None
            stopped = cancel.cancelled
            if not stopped:
                self._local_target = local
                self._take_target(target)
        if stopped:
            local.engine.close()
            return False
        self._grant_slot(choice, self.configured_window, None, local.base)
        return True

    def _follow_main_model(self) -> None:
        """At the end of a load of the main agent's model, still in `model_load` (its release
        closed the sub-agent's local one): beside a cloud model, the sub-agent's is loaded
        again; beside a local one, the target goes back to « même modèle », and says why. The
        local choice set aside then is the target again once the main agent is back on a cloud
        model (chosen, or E119's way back): what it reads stays on this workstation."""
        target = self._subagent_aside or self._subagent_target
        if target.kind != "local" or self._engine is None:
            return
        with self._lock:
            if self._cloud is None:
                self._back_to_same(target)
                return
            self._take_target(target)  # before its load: a failure leaves it, not loaded
            self._load_cancel = CancelToken()
        try:
            self._load_local(target, self._local_choice(target), False)
        finally:
            with self._lock:
                self._load_cancel = None

    def _back_to_same(self, chosen: ModelTarget) -> None:
        """Under `_lock`: `chosen`, a local model, set aside beside a local main agent."""
        label = self._local_choice(chosen).label
        self._take_target(ACTIVE, Message("session.subagent.back_to_same", label=label))
        self._subagent_aside = chosen

    def _reset_subagent(self) -> None:
        """Under `_lock`, a reset: the target of the settings again, as a launch would take it.
        Its cloud warning follows the main agent's rule: a cloud model still in use after the
        reset is not confirmed again, one that the reset brings in place of another is."""
        former = self._subagent_target.target_id
        self._take_target(self._read_target(self._subagent_setting))
        entry = self._subagent_target.entry
        if entry is not None and self._subagent_target.target_id != former:
            self._cloud_confirmed.discard(entry.id)
        if self._subagent_target.kind == "local" and self._engine is not None:
            if self._cloud is None:
                self._back_to_same(self._subagent_target)

    def _settle_local(self) -> None:
        """After a reset or its undo, in `idle`: the sub-agent's local model released when it
        is no longer the target, loaded when it is again. A refusal stays as the brick's reason."""
        target = self._subagent_target
        if self._local_target is not None and self._loaded_local(target) is None:
            with self._lock:
                if self.state != "idle":
                    return
                self._unload_local()
            self._subagent_changed(True)
        if target.kind == "local" and self._cloud is not None:
            if self._loaded_local(target) is None:
                try:
                    self._start_local(target, self._local_choice(target), save=False)
                except SendRefused:
                    logger.info("%s: not loaded again", Path(target.target_id).name)
