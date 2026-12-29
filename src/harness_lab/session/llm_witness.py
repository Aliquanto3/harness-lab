"""S3: the LLM workshop's witness model (`[llm_lab.witness]`), served beside the active one.

Loaded in this process at its first calculation, within the load registry's budget (slot
`LLM_WITNESS`), it stays loaded until another load needs its memory or the session closes. A
calculation holds it (`lease`): it is never closed under a calculation (`release`).
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from harness_lab import config
from harness_lab.messages import Message
from harness_lab.models.capabilities import Capabilities
from harness_lab.models.download import missing_files
from harness_lab.models.load_registry import LLM_WITNESS, LoadRegistry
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


class Witness:
    def __init__(
        self, cfg: config.Config, registry: LoadRegistry, factory: Callable[..., Any]
    ) -> None:
        self._cfg = cfg
        self._registry = registry
        self._factory = factory
        self._busy = threading.Lock()  # held by a calculation, or by the release
        self._owner: int | None = None  # the thread whose calculation holds `_busy`
        self._engine: Any = None
        # The file whose sha256 was read last, by (size, mtime): right, or not.
        self._checked: tuple[tuple[int, int], bool] | None = None
        self.loaded_key: tuple[int, int] | None = None  # S11: the file the engine was loaded from
        registry.release_witness = self.release

    @property
    def spec(self) -> config.WitnessModel | None:
        return self._cfg.llm_witness[0]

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
        return Message("session.llm_lab.witness.damaged", path=config.shown_path(self.path))

    def status(self, *, preview: bool = True) -> tuple[str, Message | None]:
        """`loaded`, `ready`, `absent` or `refused`, and why it cannot calculate. `preview`:
        nothing is released for it."""
        if self.loaded:
            return "loaded", None
        spec, invalid = self._cfg.llm_witness
        if spec is None:
            return "refused", invalid
        if missing_files(spec.files, config.models_dir()):
            return "absent", Message(
                "session.llm_lab.witness.absent",
                label=spec.label_text,
                file=Path(spec.load_path).name,
                folder=config.shown_path(config.models_dir()),
            )
        if self._checked is not None and self._checked == (self._signature(), False):
            return "refused", self._damaged()
        refusal = self._registry.check_component(
            Message("session.llm_lab.witness.label", label=spec.label_text),
            COST_MB * _MIB,
            LLM_WITNESS,
            preview=preview,
        )
        return ("ready", None) if refusal is None else ("refused", refusal)

    def refusal(self) -> Message | None:
        """Why a calculation cannot start now, `None` when it can."""
        return self.status()[1]

    @contextmanager
    def lease(self) -> Iterator[LabModel]:
        """The witness for one calculation, loaded first when needed (`SendRefused`: why it
        could not be); `release` waits until the calculation ends."""
        with self._busy:
            self._owner = threading.get_ident()
            try:
                if self._engine is None:
                    self._load()
                yield LabModel(self._engine, self._caps(), None, WINDOW, witness=True)
            finally:
                self._owner = None

    def _load(self) -> None:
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
            engine = self._factory(str(self.path), n_ctx=WINDOW)
        except SendRefused:
            raise
        except Exception as exc:  # noqa: BLE001 - AD-16: said, the workshop goes on
            raise SendRefused(
                Message(
                    "session.llm_lab.witness.load_failed",
                    label=spec.label_text,
                    kind=type(exc).__name__,
                )
            ) from exc
        self._engine, self.loaded_key = engine, signature
        self._registry.grant(spec.label_text, COST_MB * _MIB, LLM_WITNESS, share=SHARE_MB * _MIB)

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
                logger.warning("Fermeture du modèle témoin en échec : %s", exc)
            self._registry.release(LLM_WITNESS)
            return True
        finally:
            self._busy.release()
