"""U6: « Tout installer »: the missing extras, then the missing models, in one job. Kept out of
`app_session.py` (`AppSession` inherits `SetupQueue`), as `download_batch.py`, whose plan and
queue it reuses.

The mixin reads the session's own state (`_lock`, `state`, `_extra_missing`, `_download_items`...):
it is only ever used through `AppSession`. Reading the inventory loads nothing and sends nothing;
everything starts at `install_all`, a click.
"""

from __future__ import annotations

import math
import os
import sys
import threading
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from time import monotonic
from typing import Any, Literal

from harness_lab import config, extras
from harness_lab.messages import Lazy, Message, msg, number
from harness_lab.models import download as download_module
from harness_lab.models.engine import CancelToken
from harness_lab.session import download_batch, llm_witness
from harness_lab.session.refused import SendRefused

CHAT_TARGET = "chat_model"  # its `download_model` target, `[setup.chat_model]`
_MB = 1_000_000

Outcome = Literal["done", "restart_needed", "broken", "failed"]


@dataclass
class SetupRun:
    """One « Tout installer », kept by the session until the next one: no other job drops it."""

    extras: list[str]
    # The models an extra had to unlock: card key -> that extra.
    waiting: dict[str, str]
    names: dict[str, str]  # the models' names, by key
    index: int = 1  # 1-based: the extra being installed
    extra_since: float = field(default_factory=lambda: monotonic())  # when that extra began
    batch: download_batch.Batch | None = None  # the models' phase, once it starts
    running: bool = True
    stopping: bool = False
    stopped: bool = False
    results: list[tuple[str, Outcome, str | None]] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)  # keys of `waiting` still locked
    models_refusal: Message | None = None  # no room for the models, seen after the extras
    crashed: bool = False  # it ended on an unforeseen error: never told as a success
    dismissed: bool = False  # its outcome was closed by the learner

    def progress(self) -> dict[str, Any] | None:
        """The `setup` of `session_state`, while it runs."""
        if not self.running:
            return None
        if self.batch is not None:
            index, keys, phase = self.batch.index, self.batch.keys, "model"
        elif self.extras:
            index, keys, phase = self.index, self.extras, "extra"
        else:
            return None
        return {
            "phase": phase,
            "index": index,
            "count": len(keys),
            "key": keys[index - 1],
            "stopping": self.stopping,
        }


@dataclass
class Inventory:
    """What is missing now. `extras`: to install; `restart`: installed, waiting for a launch."""

    extras: list[str]
    restart: list[str]
    items: list[download_batch.Item]
    excluded: list[dict[str, Any]]
    names: dict[str, str]
    dest: Path
    chat_missing: bool

    @property
    def extras_bytes(self) -> int:
        return sum(extras.EXTRAS_MB[extra] for extra in self.extras) * _MB

    @property
    def models_bytes(self) -> int:
        return download_batch.total_bytes(self.items, self.dest)

    @property
    def missing(self) -> bool:
        return bool(self.extras or self.items)


def volume(path: Path) -> int | None:
    """The volume `path` is (or will be) on; `None` when it cannot be read."""
    while not path.exists() and path.parent != path:
        path = path.parent
    try:
        return os.stat(path).st_dev
    except OSError:
        return None


def room(extras_bytes: int, models_bytes: int, environment: Path, dest: Path) -> Message | None:
    """Why there is not the room: the environment's volume and the models' one, added up when
    they are the same. A volume that cannot be read refuses nothing."""
    free_env = download_module.free_bytes(environment)
    free_models = download_module.free_bytes(dest)
    here = volume(environment)
    one = here is not None and here == volume(dest)
    if one and extras_bytes and models_bytes:
        checks = [("setup.disk_full", extras_bytes + models_bytes, free_models)]
    else:
        checks = [
            ("setup.disk_full_extras", extras_bytes, free_env),
            ("setup.disk_full_models", models_bytes, free_models),
        ]
    for key, need, free in checks:
        if need and free is not None and free < need:
            return Message(
                key,
                need=Lazy(lambda lang, n=need: number(max(1, math.ceil(n / _MB)), lang)),
                free=Lazy(lambda lang, n=free: number(n // _MB, lang)),
            )
    return None


def size_text(size: int, lang: str) -> str:
    """« 150 Mo », « 1,3 Go »: a component alone is read in Mo, as on its « Installer »."""
    if size >= 1000 * _MB:
        return msg("other_models.batch.size_gb", lang, n=number(size / 1e9, lang, 1))
    return msg("other_models.batch.size_mb", lang, n=number(max(1, round(size / _MB)), lang))


class SetupQueue:
    def _init_setup(self) -> None:
        self._setup: SetupRun | None = None
        self._choosing = 0  # choices of a model under way, probe included
        self._boot_pending = False  # a boot handed to the worker, not begun
        # Bound to the diagnostic by `create_app`: whether a chat model of this workstation is
        # usable (`None`: not known yet), and the list read again once Qwen has arrived.
        self.chat_ready: Callable[[], bool | None] = lambda: (
            self._active is not None and self._active.kind != "cloud"
        )
        self.chat_arrived: Callable[[], None] = lambda: None

    @contextmanager
    def choosing_model(self) -> Iterator[None]:
        """A choice of model from its check to its boot: `diagnostic` does not say one is under
        way, and « Tout installer » must not start in the middle. `SendRefused` once it did."""
        with self._lock:
            if self.state not in ("idle", "diagnostic"):
                raise SendRefused(self._refusal_reason())
            self._choosing += 1
        try:
            yield
        finally:
            with self._lock:
                self._choosing -= 1

    # ---------- what is missing ----------

    def _setup_refusal(self) -> Message | str | None:
        """Under `_lock`: why « Tout installer » cannot start now. Accepted in `idle`, and in
        `diagnostic` once the launch's diagnostic ended without a model."""
        if self._choosing or self._boot_pending:
            return Message("setup.choosing")
        if self.state == "idle" and self._eval_run is None:
            return None
        if self.state == "diagnostic" and (
            getattr(self.reason_text, "key", "") == "session.state.no_model_ready"
        ):
            return None
        return self._refusal_reason()

    def _setup_name(self, extra: str) -> Message:
        return Message(f"install_extra.names.{extra.replace('-', '_')}")

    def _setup_inventory(self, *, unlocking: bool = True) -> Inventory:
        """`unlocking`: the extras are still to install, so a model that only waits for one of
        them is counted; `False` once they went through: such a model is left out."""
        missing = [extra for extra in extras.EXTRAS_MB if self._extra_missing(extra)]
        restart = [e for e in missing if self._install_reports.get(e, ("",))[0] == "restart_needed"]
        todo = [extra for extra in missing if extra not in restart]
        dest = config.models_dir()
        models = self._other_models_registry()["models"]

        def unlocked_by(model: dict[str, Any]) -> str | None:
            extra = {"guardrail": "guardrails", "decision": "decision"}.get(model["category"])
            if not unlocking or extra not in todo:
                return None
            return None if extra == "guardrails" and extra not in self._bricks else extra

        items, left_out = self._batch_plan(models, unlocked_by)
        names = {model["key"]: model["name_text"] for model in models}
        targets = {model["key"]: model["download_target"] for model in models}
        excluded = [
            {
                "name_text": out["name_text"],
                "reason_text": out["reason_text"],
                "href": f"/diagnostic?cible={targets[out['key']]}#autres-modeles",
            }
            for out in left_out
        ]
        first: list[download_batch.Item] = []
        chat, chat_invalid = self.cfg.setup_chat_model
        chat_missing = self.chat_ready() is False
        if chat_missing:
            self._setup_file(chat, chat_invalid, CHAT_TARGET, dest, first, names, excluded)
        witness, witness_invalid = self.cfg.llm_witness
        self._setup_file(witness, witness_invalid, llm_witness.TARGET, dest, first, names, excluded)
        for spec in self.cfg.llm_layer_models[0]:
            if download_module.missing_files(spec.files, dest):
                size = size_text(sum(f.size for f in spec.files), self._language)
                excluded.append(
                    {
                        "name_text": spec.label_text,
                        "reason_text": self._t("setup.excluded_layer_model", size=size),
                        "href": "/llm",
                    }
                )
        return Inventory(todo, restart, [*first, *items], excluded, names, dest, chat_missing)

    def _setup_file(
        self,
        spec: config.ModelFiles | None,
        invalid: Message | None,
        target: str,
        dest: Path,
        items: list[download_batch.Item],
        names: dict[str, str],
        excluded: list[dict[str, Any]],
    ) -> None:
        """A model outside the « Autres modèles » registry: Qwen, the LLM workshop's witness."""
        if spec is None:
            if invalid is not None:
                name = self._t(f"setup.undeclared.{target}")
                excluded.append(
                    {"name_text": name, "reason_text": self._text(invalid), "href": None}
                )
            return
        names[target] = spec.label_text
        if download_module.missing_files(spec.files, dest):
            items.append(download_batch.Item(target, target, tuple(spec.files)))

    # ---------- what the page draws ----------

    def setup_view(self) -> dict[str, Any]:
        """`GET /api/setup`: what is missing, what is left out and why, the room; the position
        while it runs, else the last outcome. No network, nothing loaded."""
        lang = self._language
        found = self._setup_inventory()
        with self._lock:
            run = self._setup
            running = run is not None and run.running
            refusal = None if running else self._setup_refusal()
        checking = not running and self.chat_ready() is None
        if refusal is None and checking:
            refusal = Message("setup.checking")
        disk = room(found.extras_bytes, found.models_bytes, Path(sys.prefix), found.dest)
        if refusal is None and not running and found.missing:
            refusal = disk

        def size(value: int) -> str:
            return size_text(value, lang)

        chat = None
        if found.chat_missing and CHAT_TARGET in found.names:
            taken = any(item.key == CHAT_TARGET for item in found.items)
            key = "setup.chat_missing" if taken else "setup.chat_unusable"
            chat = self._t(key, name=found.names[CHAT_TARGET])
        return {
            "missing": found.missing,
            "checking": checking,
            "nothing_text": self._t("setup.nothing"),
            "chat_text": chat,
            "extras": [
                {
                    "extra": extra,
                    "name_text": self._t(f"setup.brings.{extra.replace('-', '_')}"),
                    "size_text": size(extras.EXTRAS_MB[extra] * _MB),
                }
                for extra in found.extras
            ],
            "models": [
                {
                    "key": item.key,
                    "name_text": found.names[item.key],
                    "size_text": size(download_batch.total_bytes([item], found.dest)),
                    "extra_text": self._t("setup.with_extra", name=self._setup_name(item.extra))
                    if item.extra
                    else None,
                }
                for item in found.items
            ],
            "restart_text": self._t("setup.restart", names=self._setup_names(found.restart))
            if found.restart
            else None,
            "excluded": found.excluded,
            "extras_total_text": size(found.extras_bytes) if found.extras else None,
            "models_total_text": size(found.models_bytes) if found.items else None,
            "start_text": self._t("setup.start", size=size(found.extras_bytes + found.models_bytes))
            if found.missing
            else None,
            "free_text": self._setup_free(found.dest),
            "refusal_text": self._text(refusal) if refusal is not None else None,
            "progress": self._setup_position(run) if running else None,
            "report": self._setup_report(run, found) if run is not None and not running else None,
        }

    def _setup_names(self, names: Sequence[str]) -> str:
        return ", ".join(self._text(self._setup_name(extra)) for extra in names)

    def _setup_free(self, dest: Path) -> str | None:
        """The room left, for both volumes when there are two."""
        environment = Path(sys.prefix)
        free = download_module.free_bytes(dest)
        if free is None:
            return None
        shown = size_text(free, self._language)
        here = volume(environment)
        env_free = download_module.free_bytes(environment)
        if env_free is None or (here is not None and here == volume(dest)):
            return self._t("setup.free", size=shown)
        env_shown = size_text(env_free, self._language)
        return self._t("setup.free_two", extras=env_shown, models=shown)

    def _setup_position(self, run: SetupRun) -> dict[str, Any] | None:
        with self._lock:
            at, since = run.progress(), run.extra_since
        if at is None:
            return None
        extra = at["phase"] == "extra"
        name = self._setup_name(at["key"]) if extra else run.names.get(at["key"], at["key"])
        return at | {
            "position_text": self._t(
                f"setup.position_{at['phase']}", index=at["index"], count=at["count"], name=name
            ),
            "stop_text": self._t(
                "setup.stopping"
                if at["stopping"]
                else "setup.stop_extra"
                if extra
                else "setup.stop_model"
            ),
            "stop_note_text": None if extra else self._t("setup.stop_model_note"),
            # `uv` tells no percentage: the page counts the time from here (a model has its own).
            "elapsed_s": int(monotonic() - since) if extra else None,
        }

    def _setup_report(self, run: SetupRun, found: Inventory) -> dict[str, Any]:
        """The outcome, in lines `{kind, text, cause_text}`: `ok`, `error` or `note`."""
        lines: list[dict[str, Any]] = []

        def line(kind: str, key: str, cause: str | None = None, **kw: Any) -> None:
            lines.append({"kind": kind, "text": self._t(key, **kw), "cause_text": cause})

        done = [extra for extra, outcome, _ in run.results if outcome == "done"]
        if done:
            line("ok", "setup.report.extras_done", names=self._setup_names(done))
        batch = run.batch
        if batch is not None and batch.done:
            names = ", ".join(run.names.get(key, key) for key in batch.done)
            line("ok", "setup.report.models_done", names=names)
            if CHAT_TARGET in batch.done:
                line("note", "setup.report.chat_done", name=run.names[CHAT_TARGET])
        for extra, outcome, cause in run.results:
            if outcome in ("failed", "broken"):
                key = f"setup.report.extra_{outcome}"
                line("error", key, cause, name=self._setup_name(extra))
        if batch is not None and batch.failed:
            names = ", ".join(run.names.get(key, key) for key in batch.failed)
            line("error", "setup.report.models_failed", names=names)
        for key in run.skipped:
            line(
                "error",
                "setup.report.model_skipped",
                name=run.names.get(key, key),
                extra=self._setup_name(run.waiting[key]),
            )
        if run.models_refusal is not None:
            text = self._text(run.models_refusal)
            lines.append({"kind": "error", "text": text, "cause_text": None})
        if run.crashed:
            line("error", "setup.report.crashed")
        if run.stopped:
            during = "stopped" if batch is None else "stopped_model"
            line("note", f"setup.report.{during}")
        restart = [extra for extra, outcome, _ in run.results if outcome == "restart_needed"]
        if restart:
            line("note", "setup.report.restart", names=self._setup_names(restart))
        failed = any(entry["kind"] == "error" for entry in lines)
        if not lines:
            line("note", "setup.report.nothing")
        return {
            "failed": failed,
            "lines": lines,
            "retry": found.missing,
            "dismissed": run.dismissed,
        }

    def setup_dismissed(self) -> None:
        """The learner closed the screen: the outcome no longer opens it."""
        with self._lock:
            if self._setup is not None:
                self._setup.dismissed = True

    # ---------- the job ----------

    def install_all(self) -> str:
        """U6, class (b): one job, `download` from its start to its end: each missing extra
        (one `uv sync` each), then the models, the list read again after the extras. It gives
        back the state it found, `diagnostic` included. `SendRefused` in any other state, with
        nothing to take or without the room for all: nothing is started then."""
        with self._lock:
            refusal = self._setup_refusal()
        if refusal is None and self.chat_ready() is None:
            refusal = Message("setup.checking")
        if refusal is not None:
            raise SendRefused(refusal)
        found = self._setup_inventory()
        if not found.missing:
            raise SendRefused(Message("setup.nothing"))
        refusal = room(found.extras_bytes, found.models_bytes, Path(sys.prefix), found.dest)
        if refusal is not None:
            raise SendRefused(refusal)
        run = SetupRun(
            extras=found.extras,
            waiting={item.key: item.extra for item in found.items if item.extra},
            names=found.names,
        )
        if not found.extras:
            run.batch = download_batch.Batch(keys=[item.key for item in found.items], index=1)
        reason = Message("setup.starting")
        cancel = download_module.StopToken()
        with self._lock:
            refusal = self._setup_refusal()  # asked again: another click may have come first
            if refusal is not None:
                raise SendRefused(refusal)
            before = (self.state, self.reason_text)
            self.state, self.reason_text = "download", reason
            self._download_cancel = cancel
            self._downloading_target = (
                f"extra:{found.extras[0]}" if found.extras else found.items[0].target
            )
            self._download_batch = None  # « Tout télécharger »'s outcome, as any other job
            self._setup = run
            for extra in found.extras:  # an earlier attempt's outcome
                self._install_reports.pop(extra, None)
            # `close` waits for this thread: uv does not outlive HarnessLab (AD-21).
            self._install_thread = threading.Thread(
                target=self._run_install_all,
                args=(run, cancel, before),
                name="harness-lab-install-all",
                daemon=True,
            )
        self._emit_state()
        self._install_thread.start()
        return reason

    def _run_install_all(
        self, run: SetupRun, cancel: CancelToken, before: tuple[str, str | None]
    ) -> None:
        try:
            self._setup_extras(run, cancel)
            if not cancel.cancelled and not self._install_stop.is_set():
                self._setup_models(run, cancel)
        except extras.InstallStopped:
            return  # HarnessLab closes: no state left to give back
        except Exception as exc:  # noqa: BLE001 - AD-16: a state, never a stuck « download »
            run.crashed = True
            self._error(
                Message("setup.failed"),
                f"{type(exc).__name__}: {exc}",
                Message("setup.failed_effect"),
            )
        self._end_setup(run, cancel, before)

    def _setup_extras(self, run: SetupRun, cancel: CancelToken) -> None:
        def announce(extra: str) -> bool:
            if cancel.cancelled:
                return False
            with self._lock:
                run.index = run.extras.index(extra) + 1
                run.extra_since = monotonic()
                self._downloading_target = f"extra:{extra}"
                self.reason_text = Message(
                    "setup.position_extra",
                    index=run.index,
                    count=len(run.extras),
                    name=self._setup_name(extra),
                )
            self._emit_state()
            self._emit_bricks()  # its « Installer » shows this one's progress
            return True

        for extra, failure in extras.run_installs(
            run.extras,
            cwd=config.repo_root(),
            environment=sys.prefix,
            stop=self._install_stop,
            before=announce,
        ):
            outcome, cause = self._extra_settled(extra, failure)
            with self._lock:
                run.results.append((extra, outcome, cause))

    def _setup_models(self, run: SetupRun, cancel: CancelToken) -> None:
        found = self._setup_inventory(unlocking=False)  # an extra just installed unlocks some
        items = found.items
        taken = {item.key for item in items}
        with self._lock:
            run.names |= found.names
            run.skipped = [key for key in run.waiting if key not in taken]
        if not items:
            return
        refusal = room(0, found.models_bytes, Path(sys.prefix), found.dest)
        if refusal is not None:
            run.models_refusal = refusal
            return
        batch = download_batch.Batch(keys=[item.key for item in items], index=1)
        with self._lock:
            run.batch = batch
        self._download_items(items, batch, found.dest, cancel, "setup.model_progress")

    def _end_setup(
        self, run: SetupRun, cancel: CancelToken, before: tuple[str, str | None]
    ) -> None:
        closing = self._install_stop.is_set()
        if not closing and run.batch is not None and CHAT_TARGET in run.batch.done:
            try:
                self.chat_arrived()  # before the state: the page then reads a list that has it
            except Exception:  # noqa: BLE001, S110 - AD-16: the file is there, a launch lists it
                pass
        with self._lock:
            run.running, run.stopped, run.dismissed = False, cancel.cancelled, False
            self._download_cancel = None
            self._downloading_target = None
        self._end_download(before[1], before[0])
        try:
            if any(e == "compression" and outcome == "done" for e, outcome, _ in run.results):
                self._request_compression_sync()  # the brick was wanted: its library loads now
        except RuntimeError:  # the session is closing: nothing left to load
            pass

    def _setup_stop_asked(self) -> None:
        """« Arrêter » during an extra: `uv` finishes it, nothing else starts, and it says so."""
        with self._lock:
            run, cancel = self._setup, self._download_cancel
            if run is None or not run.running or run.stopping:
                return
            if cancel is None or not cancel.cancelled:  # what `stop` ended was another job
                return
            run.stopping = True
            if run.batch is None:
                self.reason_text = Message(
                    "setup.stopping_after", name=self._setup_name(run.extras[run.index - 1])
                )
        self._emit_state()
