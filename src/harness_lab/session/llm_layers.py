"""S11: the layers of the witness read on the learner's own text (« Répétition », « Le film »).
S24: or of a larger model; each call receives the one to read (`Witness`), whose failures are
its own.

`LayerLab` holds what the session needs around `models/layer_reader`: the check run in a child
process before the witness is touched, the failures that grey the button until a restart, the
memory slot, and the last reading, in memory only. The text and its tokens go nowhere else: no
journal, no log, no message.
"""

from __future__ import annotations

import ctypes
import json
import subprocess
import sys
import threading
import weakref
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from importlib import metadata
from typing import Any

from harness_lab import extras
from harness_lab.messages import Message
from harness_lab.models.engine import CancelToken
from harness_lab.models.gguf_meta import GGUFError
from harness_lab.models.load_registry import LLM_LAYERS, LoadRegistry
from harness_lab.session.llm_transformation import load_transformation, look
from harness_lab.session.llm_witness import Witness
from harness_lab.session.refused import SendRefused

TARGET = "llm_layers"  # S24: `download_model`'s, `llm_layers:<id>`
TOKEN_LIMIT = 64
COST_MB = 200  # measured: 194 Mo of private memory after several readings
CHECK_TIMEOUT_S = 30.0
_MIB = 1024**2
_KEY = "session.llm_lab.layers"
_TRANSIENT = ("context", "file", "unreadable")  # these may pass: tried again at the next request

type _Key = tuple[str | None, str | None, tuple[int, int] | None]


class _Stop:
    """`extras.run_program`'s stop: HarnessLab closes, or « Arrêter »."""

    def __init__(self, closing: threading.Event, cancel: CancelToken | None) -> None:
        self._closing, self._cancel = closing, cancel

    def is_set(self) -> bool:
        return self._closing.is_set() or (self._cancel is not None and self._cancel.cancelled)


def probe_argv(path: str | None) -> list[str]:
    """The check's child process; the seam the end-to-end launcher may replace."""
    return [sys.executable, "-m", "harness_lab.models.layer_probe", *([path] if path else [])]


def _version() -> str | None:
    try:
        return metadata.version("llama-cpp-python")
    except metadata.PackageNotFoundError:
        return None


# ---------- the document: pure ----------


def settled(leads: Sequence[int], answer: int) -> int | None:
    """The first layer, counted from 1, from which `answer` leads every reading to the end;
    `None` when the last reading puts another token first (a near tie with the output)."""
    first = None
    for number in range(len(leads), 0, -1):
        if leads[number - 1] != answer:
            break
        first = number
    return first


def lead_changes(leads: Sequence[int]) -> int:
    """How many times the leading token changes from one layer to the next."""
    return sum(a != b for a, b in zip(leads, leads[1:], strict=False))


def _look(attention: Sequence[float]) -> dict[str, Any] | None:
    try:
        return look(attention, [])
    except ValueError:  # one or two tokens, or everything on the first: no arc to draw
        return None


def document(
    text: str,
    ids: Sequence[int],
    reading: Any,
    pieces: Callable[[Sequence[int]], list[bytes]],
    header: dict[str, Any],
) -> dict[str, Any]:
    """The recorded document's shape, with `live` and one phrase. The bars are the output's
    first candidates (`t1` to `t5`). `lead`: the bar of the leading token by its id, `None` out
    of them (two tokens may read the same)."""
    keys = [f"t{n}" for n in range(1, len(reading.output) + 1)]
    kept = [token for token, _ in reading.output]
    known: dict[int, str] = {}

    def shown(token: int) -> str:
        if token not in known:
            known[token] = pieces([token])[0].decode("utf-8", "replace")
        return known[token]

    def pairs(rows: Sequence[tuple[int, float]]) -> list[list[Any]]:
        return [[shown(token), round(p, 4)] for token, p in rows]

    def film(frame: Any) -> dict[str, Any]:
        lead = frame.top[0][0]
        return {
            "groups": {key: round(p, 4) for key, p in zip(keys, frame.groups, strict=True)},
            "others": round(max(0.0, 1 - sum(frame.groups)), 4),
            "top": pairs(frame.top[:1])[0],
            "lead": keys[kept.index(lead)] if lead in kept else None,
        }

    layers = []
    for n, weights in enumerate(reading.attention):
        attention = [round(a, 4) for a in weights]
        layers.append(
            {
                "attention": attention,
                "after_look": pairs(reading.frames[2 * n + 1].top),
                "after_compute": pairs(reading.frames[2 * n + 2].top),
                "numbers": dict(
                    zip(
                        ("before_look", "after_look", "after_compute"),
                        reading.numbers[2 * n : 2 * n + 3],
                        strict=True,
                    )
                ),
                "look": _look(attention),
            }
        )
    leads = [frame.top[0][0] for frame in reading.frames[2::2]]
    output = pairs(reading.output)
    return {
        "live": True,
        **header,
        "film_groups": {key: [word] for key, (word, _) in zip(keys, output, strict=True)},
        "phrases": [
            {
                "id": "live",
                "prompt": text,
                "answer": output[0][0],
                "tokens": [shown(token) for token in ids],
                "country_tokens": [],
                "city_tokens": [],
                "phases": [],
                "key_layers": {},
                "hidden": None,
                "layers": layers,
                "output": output,
                "answer_output": output[0][1],
                "film": [film(frame) for frame in reading.frames],
                "settled": settled(leads, kept[0]),
                "lead_changes": lead_changes(leads),
            }
        ],
        "similarity": {},
    }


# ---------- around the reading ----------


class LayerLab:
    def __init__(self, registry: LoadRegistry, closing: threading.Event) -> None:
        self._registry = registry
        self._closing = closing
        self._checking = threading.Lock()  # one child at a time
        self._timeouts = 0  # the checks stopped past `CHECK_TIMEOUT_S`
        self._results: dict[_Key, Message | None] = {}  # `None`: the check passed
        # The engine whose reference sentence was read, and what was read of its file.
        self._ready: tuple[weakref.ref[Any], Any] | None = None
        self.last: dict[str, Any] | None = None  # the last reading that passed its checks

    def _key(self, model: Witness) -> _Key:
        return _version(), model.spec.id if model.spec else None, model.file_key

    def known_failure(self, model: Witness) -> Message | None:
        """Why the reading is off until a restart, when a check already said so."""
        return self._results.get(self._key(model))

    def _message(self, model: Witness, code: str, detail: str) -> Message:
        named = model.model is not None and code in ("file", "unreadable")  # not « témoin »
        return Message(
            f"{_KEY}.{code}{'_model' if named else ''}",
            detail=detail,
            version=_version() or "?",
            label=model.spec.label_text if model.spec else "?",
        )

    def _failure(self, model: Witness, key: _Key, code: str, detail: str) -> Message:
        message = self._message(model, code, detail)
        if code not in _TRANSIENT:
            self._results[key] = message
        return message

    def check(self, model: Witness, cancel: CancelToken | None = None) -> Message | None:
        """Why the readings are not available, `None` when they are: the child's answer, kept
        for this llama-cpp-python and this file. Past `CHECK_TIMEOUT_S`, nothing is kept, but
        the requests that waited for that child get its answer: one more each would outlast the
        page's own patience."""
        stop = _Stop(self._closing, cancel)
        slow = Message(f"{_KEY}.slow", seconds=str(round(CHECK_TIMEOUT_S)))
        timeouts = self._timeouts
        while not self._checking.acquire(timeout=0.2):
            if stop.is_set():
                return Message(f"{_KEY}.stopped")
        try:
            key = self._key(model)
            if key in self._results:
                return self._results[key]
            if self._timeouts != timeouts:
                return slow
            path = str(model.path) if key[2] is not None else None
            try:
                done = extras.run_program(
                    probe_argv(path),
                    stop=stop,  # type: ignore[arg-type]
                    timeout=CHECK_TIMEOUT_S,
                )
            except extras.InstallStopped:
                return Message(f"{_KEY}.stopped")
            except subprocess.TimeoutExpired:
                self._timeouts += 1
                return slow
            except OSError as exc:  # the child could not start: another try may
                return self._message(model, "context", type(exc).__name__)
            try:
                answer = json.loads(done.stdout.strip().splitlines()[-1])
                ok, code, detail = answer["ok"], answer.get("code"), answer.get("detail")
            except (IndexError, ValueError, TypeError, KeyError, AttributeError):
                return self._failure(model, key, "crashed", str(done.returncode))
            if ok is True and done.returncode:  # it answered, then crashed while closing
                return self._failure(model, key, "crashed", str(done.returncode))
            if ok is True:
                self._results[key] = None
                return None
            return self._failure(model, key, str(code), str(detail))
        finally:
            self._checking.release()

    def read(
        self,
        model: Witness,
        engine: Any,
        text: str,
        tokenize: Callable[[str], Sequence[int]],
        cancel: CancelToken,
    ) -> dict[str, Any] | None:
        """The document of `text` (`TOKEN_LIMIT` tokens at most), kept as `last`; `None` once
        stopped. Under `model`'s lease. Raises `SendRefused`: why nothing is shown."""
        key = self._key(model)
        llm = getattr(engine, "_llm", None)
        if llm is None:
            raise SendRefused(self._failure(model, key, "engine", ""))
        refusal = self._registry.check_component(
            Message(f"{_KEY}.label"), COST_MB * _MIB, LLM_LAYERS
        )
        if refusal is not None:
            raise SendRefused(refusal)
        from harness_lab.models.layer_reader import LayerReadError

        self._registry.grant("llm_lab.layers", COST_MB * _MIB, LLM_LAYERS)
        try:
            return self._read(model, engine, llm, text, tokenize, cancel)
        except LayerReadError as exc:
            raise SendRefused(self._failure(model, key, exc.code, exc.detail)) from None
        except (AttributeError, TypeError, ctypes.ArgumentError) as exc:
            raise SendRefused(self._failure(model, key, "interface", type(exc).__name__)) from None
        finally:
            self._registry.release(LLM_LAYERS)

    def _read(
        self,
        model: Witness,
        engine: Any,
        llm: Any,
        text: str,
        tokenize: Callable[[str], Sequence[int]],
        cancel: CancelToken,
    ) -> dict[str, Any] | None:
        import llama_cpp

        from harness_lab.models import layer_reader
        from harness_lab.models.layer_probe import read_file

        if model.file_key != model.loaded_key:
            raise layer_reader.LayerReadError("file", "changed")
        lib = layer_reader.load_library(llama_cpp)

        def layers(weights: Any, ids: Sequence[int]) -> Any:
            return layer_reader.read_layers(llm, weights, ids, cancel, api=llama_cpp, lib=lib)

        weights = None
        if self._ready is not None and self._ready[0]() is engine:
            weights = self._ready[1]
        measured = load_transformation()
        try:
            if weights is None:
                # A flat output (a short text) proves little: the first recorded sentence, whose
                # output is strong, is read first on this very file.
                weights = read_file(model.path, lambda: layer_reader.Weights(model.path, lib))
                if layers(weights, tokenize(measured["phrases"][0]["prompt"])) is None:
                    return None
                self._ready = weakref.ref(engine), weights
            ids = tokenize(text)
            reading = layers(weights, ids)
        except (OSError, GGUFError) as exc:  # locked or cut since the check
            raise layer_reader.LayerReadError("unreadable", type(exc).__name__) from None
        if reading is None:
            return None
        spec = model.spec
        assert spec is not None
        header = {
            "model": {
                "id": spec.id,
                "name": spec.label_text,
                "layers": weights.layers,
                "heads": weights.heads,
                "width": weights.width,
                "vocabulary": weights.vocabulary,
            },
            "file": model.path.name,
            "sha256": spec.load_file.sha256,
            "llama_cpp_python": _version(),
            "date": datetime.now(UTC).isoformat(timespec="seconds"),
        }
        self.last = document(text, ids, reading, engine.token_pieces, header)
        return self.last

    def forget(self) -> None:
        self.last = None
