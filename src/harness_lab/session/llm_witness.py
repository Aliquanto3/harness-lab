"""S3: the LLM workshop's witness model (`[llm_lab.witness]`), served beside the active one.
S24: also, one `Witness` each, the larger models read on the learner's text only
(`[[llm_lab.layer_models]]`).

Loaded in this process at its first calculation, within the load registry's budget (slot
`LLM_WITNESS`), it stays loaded until another load needs its memory or the session closes. A
calculation holds it (`lease`): it is never closed under a calculation (`release`).
"""

from __future__ import annotations

import logging
import math
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from harness_lab import config
from harness_lab.messages import Lazy, Message, number
from harness_lab.models.capabilities import Capabilities
from harness_lab.models.download import missing_files
from harness_lab.models.engine import CancelToken
from harness_lab.models.load_registry import LLM_LAYER_MODEL, LLM_WITNESS, LoadRegistry
from harness_lab.rag.index import file_sha256
from harness_lab.session.refused import SendRefused

logger = logging.getLogger(__name__)

TARGET = "llm_witness"  # its `download_model` target
WINDOW = 2048  # the prompt (2 000 characters at most), the output reserve and room left
# Measured on Granite 4.0 350M Q8_0: 541 to 570 Mo with 512 tokens (S2), 44 Mo more of KV
# cache for `WINDOW`; and what a release surely gives back, the lowest increase measured.
COST_MB = 640
SHARE_MB = 440
RELEASE_WAIT_S = 5.0  # another thread's load waits this long for the calculation under way
_MIB = 1024**2


@dataclass(frozen=True)
class LabModel:
    """The model a request of the LLM workshop runs on: the active one, or the witness."""

    engine: Any
    caps: Capabilities
    cloud: config.CloudModel | None
    window: int
    served: bool = False  # by a local server: its stream gives fragments, not tokens
    witness: bool = False


def _stop_if(cancel: CancelToken | None) -> None:
    if cancel is not None and cancel.cancelled:
        raise LoadStopped


class LoadStopped(Exception):  # noqa: N818 - not an error
    """« Arrêter » before the model could calculate (what it had begun is finished first)."""


class Witness:
    """The witness or, S24, `model`: its own file, cost and slot, read without being mapped in
    memory (its measured cost holds for that). The registry frees them in the order they are
    built."""

    def __init__(
        self,
        cfg: config.Config,
        registry: LoadRegistry,
        factory: Callable[..., Any],
        model: config.LayerModel | None = None,
    ) -> None:
        self.model = model
        self.slot = f"{LLM_LAYER_MODEL}.{model.id}" if model else LLM_WITNESS
        self._cost = (model.cost_mb if model else COST_MB) * _MIB
        self._share = (model.share_mb if model else SHARE_MB) * _MIB
        self._options = {"use_mmap": False} if model else {}
        self._key = f"session.llm_lab.{'layer_model' if model else 'witness'}"
        self._cfg = cfg
        self._registry = registry
        self._factory = factory
        self._busy = threading.Lock()  # held by a calculation, or by the release
        self._owner: int | None = None  # the thread whose calculation holds `_busy`
        self._engine: Any = None
        # The file whose sha256 was read last, by (size, mtime): right, or not.
        self._checked: tuple[tuple[int, int], bool] | None = None
        self.loaded_key: tuple[int, int] | None = None  # S11: the file the engine was loaded from
        registry.releasable[self.slot] = self.release

    @property
    def spec(self) -> config.ModelFiles | None:
        return self.model or self._cfg.llm_witness[0]

    @property
    def path(self) -> Path:
        assert self.spec is not None
        return config.models_dir() / self.spec.load_path

    @property
    def loaded(self) -> bool:
        return self._engine is not None

    @property
    def file_key(self) -> tuple[int, int] | None:
        """S11: the file on the disk now, by (size, mtime); `None` without it."""
        return self._signature() if self.spec is not None else None

    def _signature(self) -> tuple[int, int] | None:
        try:
            stat = self.path.stat()
        except OSError:
            return None
        return stat.st_size, stat.st_mtime_ns

    def _damaged(self) -> Message:
        assert self.spec is not None
        return Message(
            f"{self._key}.damaged",
            label=self.spec.label_text,
            path=config.shown_path(self.path),
        )

    def _no_memory(self, preview: bool) -> Message | None:
        """S24: what lacks, by itself: counted without the models that would leave for it."""
        assert self.model is not None
        lacks = self._registry.shortfall(self._cost, preview=preview)
        if not lacks:
            return None
        missing = math.ceil(lacks / _MIB)
        return Message(
            f"{self._key}.no_memory",
            label=self.model.label_text,
            missing=Lazy(lambda lang: number(missing, lang)),
            advice=self._registry.component_advice,
        )

    def status(self, *, preview: bool = True) -> tuple[str, Message | None]:
        """`loaded`, `ready`, `absent` or `refused`, and why it cannot calculate. `preview`:
        nothing is released for it."""
        if self.loaded:
            return "loaded", None
        spec = self.spec
        if spec is None:
            return "refused", self._cfg.llm_witness[1]
        if self.model is not None:
            if preview and self._owner is not None:  # being loaded: its memory counts already
                return "ready", None
            refusal = self._no_memory(preview)
            if refusal is not None:  # before `absent`: no download for a model that cannot fit
                return "refused", refusal
        absent = bool(missing_files(spec.files, config.models_dir()))
        damaged = self._checked is not None and self._checked == (self._signature(), False)
        if damaged and not absent:
            return "refused", self._damaged()
        if self.model is None:
            refusal = self._registry.check_component(
                Message("session.llm_lab.witness.label", label=spec.label_text),
                self._cost,
                self.slot,
                preview=preview or absent,  # nothing leaves for a file that is not there
            )
            if refusal is not None:  # T6: before `absent` too, no download that cannot run
                return "refused", refusal
        if absent:
            return "absent", Message(
                f"{self._key}.absent",
                label=spec.label_text,
                file=Path(spec.load_path).name,
                folder=config.shown_path(config.models_dir()),
            )
        return "ready", None

    def refusal(self) -> Message | None:
        """Why a calculation cannot start now, `None` when it can."""
        return self.status()[1]

    @contextmanager
    def lease(self, cancel: CancelToken | None = None) -> Iterator[LabModel]:
        """The witness for one calculation, loaded first when needed (`SendRefused`: why it
        could not be); `release` waits until the calculation ends. S24: `cancel`, looked at
        around the reading of the file and the load (`LoadStopped`)."""
        with self._busy:
            self._owner = threading.get_ident()
            try:
                if self._engine is None:
                    self._load(cancel)
                _stop_if(cancel)
                yield LabModel(self._engine, self._caps(), None, WINDOW, witness=True)
            finally:
                self._owner = None

    def _load(self, cancel: CancelToken | None = None) -> None:
        _stop_if(cancel)
        reason = self.status(preview=False)[1]
        if reason is not None:
            raise SendRefused(reason)
        spec, signature = self.spec, self._signature()
        assert spec is not None
        expected = spec.load_file.sha256.lower()
        try:
            if signature is not None and self._checked != (signature, True) and expected:
                self._checked = signature, file_sha256(self.path) == expected
                if not self._checked[1]:
                    raise SendRefused(self._damaged())
            _stop_if(cancel)
            engine = self._factory(str(self.path), n_ctx=WINDOW, **self._options)
        except (SendRefused, LoadStopped):
            raise
        except Exception as exc:  # noqa: BLE001 - AD-16: said, the workshop goes on
            raise SendRefused(
                Message(
                    f"{self._key}.load_failed",
                    label=spec.label_text,
                    kind=type(exc).__name__,
                )
            ) from exc
        self._engine, self.loaded_key = engine, signature
        self._registry.grant(spec.label_text, self._cost, self.slot, share=self._share)

    def _caps(self) -> Capabilities:
        """It continues a text: no template, no reasoning, no tool, no stop sequence."""
        return Capabilities(
            family="witness",
            chat_template=None,
            tool_call_parser=None,
            stop_sequences=(),
            reasoning_variable=None,
            native_context=None,
            reasoning_tags=None,
        )

    def release(self) -> bool:
        """The witness closed and its slot released. `False` when a calculation holds it: on
        this very thread (the load asked in the middle of it), or for `RELEASE_WAIT_S` more."""
        if self._owner == threading.get_ident():
            return False
        if not self._busy.acquire(timeout=RELEASE_WAIT_S):
            return False
        try:
            engine, self._engine = self._engine, None
            if engine is None:
                return False
            try:
                engine.close()
            except Exception as exc:  # noqa: BLE001 - AD-16: forgotten all the same
                logger.warning("Fermeture d'un modèle de l'Atelier LLM en échec : %s", exc)
            self._registry.release(self.slot)
            return True
        finally:
            self._busy.release()
