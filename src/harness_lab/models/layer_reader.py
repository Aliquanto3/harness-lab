"""S11: reads the sheet of the last token after every layer of a model llama.cpp already loaded,
on a text of `TOKEN_LIMIT` tokens at most.

The reading shares the engine's model and opens a second context for the time of one call: its
`cb_eval` copies three tensors per layer. Each sheet is then read as the last one is (normalised,
compared with every token) from the file's own table, a block of rows at a time: never mapped,
never unfolded whole. `ggml-base`, shipped with llama-cpp-python, reads and unfolds the weights.

Nothing is returned that was not checked: every tensor expected, the look adding up to 1, finite
values, and the last reading at one point at most from the engine's own output. No error raised
here carries the text nor its tokens. A native crash is not an exception: `layer_probe` tries the
whole path in a child process first.
"""

from __future__ import annotations

import ctypes
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from harness_lab.models.engine import CancelToken
from harness_lab.models.gguf_meta import dimensions_from_header, read_metadata

TOKEN_LIMIT = 64
CONTEXT = 128
CANDIDATES = 5
NUMBERS = 6  # the first numbers of a sheet, as the recorded measures keep
ROWS = 4096  # rows of the table unfolded at once
MAX_GAP = 0.01  # 1 point, over the whole vocabulary
MAX_LOOK_GAP = 0.01


class LayerReadError(RuntimeError):
    """A reading that must not be shown. `code`: `interface` (a symbol, a field or a tensor is
    not the one expected), `weights` (a type of weights this reader cannot round), `mismatch`
    (the checks fail), `context` (llama.cpp could not open its context or compute), `file` (the
    file is not the one loaded). `detail` is technical and never holds the text."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


@dataclass(frozen=True)
class Frame:
    """One reading: the most probable tokens, and the output's first candidates in it."""

    top: list[tuple[int, float]]
    groups: list[float]


@dataclass(frozen=True)
class Reading:
    output: list[tuple[int, float]]  # the engine's own, the most probable first
    frames: list[Frame]  # the start, then two per layer
    numbers: list[list[float]]  # the first ones of each sheet, in the order of `frames`
    attention: list[list[float]]  # what the last token looks at, per layer, mean of the heads
    gap: float  # the last reading against the engine's output


# ---------- ggml-base ----------


class _InitParams(ctypes.Structure):
    _fields_ = [("no_alloc", ctypes.c_bool), ("ctx", ctypes.c_void_p)]


_P, _S, _I64 = ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int64
_SIGNATURES: dict[str, tuple[Any, list[Any]]] = {
    "ggml_get_name": (ctypes.c_char_p, [_P]),
    "ggml_nbytes": (_S, [_P]),
    "ggml_backend_tensor_get": (None, [_P, _P, _S, _S]),
    "ggml_type_name": (ctypes.c_char_p, [ctypes.c_int]),
    "ggml_row_size": (_S, [ctypes.c_int, _I64]),
    "gguf_init_from_file": (_P, [ctypes.c_char_p, _InitParams]),
    "gguf_free": (None, [_P]),
    "gguf_find_tensor": (_I64, [_P, ctypes.c_char_p]),
    "gguf_get_tensor_type": (ctypes.c_int, [_P, _I64]),
    "gguf_get_tensor_size": (_S, [_P, _I64]),
    "gguf_get_tensor_offset": (_S, [_P, _I64]),
    "gguf_get_data_offset": (_S, [_P]),
}


def ggml_base(folder: Path) -> Path:
    """`ggml-base`, shipped next to llama.cpp: a `.dll`, a `.so` or a `.dylib`."""
    for name in ("ggml-base.dll", "libggml-base.so", "libggml-base.dylib"):
        if (folder / name).is_file():
            return folder / name
    for path in sorted(folder.glob("libggml-base.*")):  # versioned: `libggml-base.so.0`
        return path
    raise LayerReadError("interface", "ggml-base")


def load_library(api: Any) -> Any:
    """`ggml-base` of this llama-cpp-python (`api`), already in memory, its calls declared."""
    lib = ctypes.CDLL(str(ggml_base(Path(api.__file__).parent / "lib")))
    for name, (restype, argtypes) in _SIGNATURES.items():
        call = _symbol(lib, name)
        call.restype, call.argtypes = restype, argtypes
    return lib


def _symbol(holder: Any, name: str) -> Any:
    try:
        return getattr(holder, name)
    except AttributeError:
        raise LayerReadError("interface", name) from None


# ---------- the file ----------


def _block(weight_type: str) -> int:
    """The values llama.cpp rounds together before it multiplies them by weights of this type
    (0: none). Raises on a type whose rounding is not known."""
    if weight_type == "bf16":
        return 0
    if weight_type == "q8_0":
        return 32
    if weight_type.startswith("q") and weight_type.endswith("_K"):
        return 256
    raise LayerReadError("weights", weight_type)


def as_engine_input(values: np.ndarray, weight_type: str) -> np.ndarray:
    """`values` rounded to 8 bits as llama.cpp does before it multiplies them by quantized
    weights (`scripts/record_llm_transformation.py` holds the same rule: a test compares)."""
    size = _block(weight_type)
    if not size:
        return values
    blocks = values.reshape(-1, size)
    largest = blocks[np.arange(len(blocks)), np.abs(blocks).argmax(1)][:, None]
    step = np.where(largest == 0, 1, largest / (127 if size == 32 else -127))
    rounded = np.clip(np.rint(blocks / step), -127, 127) * step
    return rounded.reshape(values.shape).astype(np.float32)


@dataclass(frozen=True)
class _Table:
    offset: int
    type_name: str
    row_bytes: int
    rows: int


class Weights:
    """What a reading needs of a GGUF file: its sizes, its scales, its last normalisation and
    where its tables are. No handle stays open and no table in memory."""

    def __init__(self, path: Path, lib: Any) -> None:
        self.path = Path(path)
        self._lib = lib
        header = read_metadata(self.path)
        arch = header.get("general.architecture")
        sizes = dimensions_from_header(header)

        def size(name: str) -> int:
            value = sizes[name]
            if value is None:
                raise LayerReadError("interface", name)
            return value

        def scale(name: str) -> float:
            return float(header.get(f"{arch}.{name}") or 1.0)

        self.layers = size("layer_count")
        self.heads = size("head_count")
        self.width = size("embedding_length")
        epsilon = header.get(f"{arch}.attention.layer_norm_rms_epsilon")
        if epsilon is None:
            raise LayerReadError("interface", "layer_norm_rms_epsilon")
        self.epsilon = float(epsilon)
        self.logit_scale = scale("logit_scale")
        self.embedding_scale = scale("embedding_scale")

        handle = lib.gguf_init_from_file(str(self.path).encode(), _InitParams(True, None))
        if not handle:
            raise LayerReadError("interface", "gguf_init_from_file")
        try:
            start = lib.gguf_get_data_offset(handle)

            def table(name: str) -> _Table | None:
                index = lib.gguf_find_tensor(handle, name.encode())
                if index < 0:
                    return None
                kind = lib.gguf_get_tensor_type(handle, index)
                row = lib.ggml_row_size(kind, self.width)
                return _Table(
                    start + lib.gguf_get_tensor_offset(handle, index),
                    lib.ggml_type_name(kind).decode(),
                    row,
                    lib.gguf_get_tensor_size(handle, index) // row,
                )

            embeddings, norm = table("token_embd.weight"), table("output_norm.weight")
            output = table("output.weight") or embeddings
        finally:
            lib.gguf_free(handle)
        if embeddings is None or norm is None or output is None:
            raise LayerReadError("interface", "token_embd.weight, output_norm.weight")
        _block(output.type_name)  # refused before any computation
        self.embeddings, self.output = embeddings, output
        self.vocabulary = output.rows
        self.norm = self.rows(norm, 0, 1)[0]

    def rows(self, table: _Table, start: int, count: int) -> np.ndarray:
        """`count` rows from `start`, unfolded in 32-bit floats."""
        size = count * table.row_bytes
        with open(self.path, "rb") as f:
            f.seek(table.offset + start * table.row_bytes)
            data = f.read(size)
        if len(data) != size:
            raise LayerReadError("file", "short read")
        shape = (count, self.width)
        if table.type_name == "f32":
            return np.frombuffer(data, np.float32).reshape(shape)
        unfold = _symbol(self._lib, self._unfolder(table.type_name))
        unfold.restype, unfold.argtypes = None, [_P, _P, _I64]
        values = np.empty(shape, np.float32)
        unfold(ctypes.cast(ctypes.c_char_p(data), _P), values.ctypes.data, values.size)
        return values

    @staticmethod
    def _unfolder(type_name: str) -> str:
        if type_name == "f16":
            return "ggml_fp16_to_fp32_row"
        if type_name == "bf16":
            return "ggml_bf16_to_fp32_row"
        _block(type_name)
        return f"dequantize_row_{type_name}"


# ---------- the computation ----------


class _Tap:
    """The callback of the second context: it copies what the page shows, nothing else. After an
    exception or a stop it answers `False` to every call; `llama_decode` may still return 0."""

    def __init__(self, lib: Any, weights: Weights, count: int, cancel: CancelToken) -> None:
        self._lib, self._weights, self._count, self._cancel = lib, weights, count, cancel
        self.sheets: dict[str, np.ndarray] = {}
        self.attention: dict[str, np.ndarray] = {}
        self.error: BaseException | None = None
        self.stopped = False
        numbers = range(weights.layers)
        self._sheet_names = {f"{kind}-{n}" for n in numbers for kind in ("ffn_inp", "l_out")}
        self._look_names = {f"kq_soft_max-{n}" for n in numbers}

    def __call__(self, tensor: int, ask: bool, _data: Any) -> bool:
        if self.error is not None or self.stopped:
            return False
        try:
            if self._cancel.cancelled:
                self.stopped = True
                return False
            name = self._lib.ggml_get_name(tensor).decode("utf-8", "replace")
            if ask:
                return name in self._sheet_names or name in self._look_names
            if name in self._sheet_names:
                self.sheets[name] = self._last_row(tensor)
            elif name in self._look_names:
                self.attention[name] = self._look(tensor)
            return True
        except BaseException as exc:  # noqa: BLE001 - ctypes would swallow it
            self.error = exc
            return False

    def _get(self, tensor: int, offset: int, count: int) -> np.ndarray:
        values = np.empty(count, np.float32)
        self._lib.ggml_backend_tensor_get(tensor, values.ctypes.data, offset, values.nbytes)
        return values

    def _last_row(self, tensor: int) -> np.ndarray:
        size, row = self._lib.ggml_nbytes(tensor), self._weights.width * 4
        if size < row or size % row:
            raise LayerReadError("interface", "sheet size")
        return self._get(tensor, size - row, self._weights.width)

    def _look(self, tensor: int) -> np.ndarray:
        size = self._lib.ggml_nbytes(tensor)
        width, rest = divmod(size, 4 * self._weights.heads * self._count)
        if rest or width < self._count:
            raise LayerReadError("interface", "look size")
        heads = self._get(tensor, 0, size // 4).reshape(self._weights.heads, self._count, width)
        return heads[:, -1, : self._count].mean(0)

    def missing(self) -> list[str]:
        return sorted(
            (self._sheet_names - set(self.sheets)) | (self._look_names - set(self.attention))
        )


def _softmax(logits: np.ndarray) -> np.ndarray:
    wide = logits.astype(np.float64)
    e = np.exp(wide - wide.max())
    return e / e.sum()


def _top(probs: np.ndarray) -> list[tuple[int, float]]:
    count = min(CANDIDATES, len(probs))
    best = np.argpartition(-probs, count - 1)[:count]
    return [(int(i), float(probs[i])) for i in best[np.argsort(-probs[best], kind="stable")]]


def _decode(
    llm: Any, weights: Weights, ids: Sequence[int], cancel: CancelToken, api: Any, lib: Any
) -> tuple[_Tap, np.ndarray] | None:
    """The engine's own logits after `ids`, and what the callback copied on the way; `None`
    when `cancel` came first. The context is freed before the callback is let go."""
    params = _symbol(api, "llama_context_default_params")()
    for name in ("cb_eval", "flash_attn_type", "n_ctx", "n_batch", "n_ubatch"):
        _symbol(params, name)
    params.n_ctx = CONTEXT
    params.n_batch = params.n_ubatch = TOKEN_LIMIT
    params.flash_attn_type = _symbol(api, "LLAMA_FLASH_ATTN_TYPE_DISABLED")
    params.n_threads = llm.n_threads
    params.n_threads_batch = llm.n_threads_batch
    tap = _Tap(lib, weights, len(ids), cancel)
    callback = type(params.cb_eval)(tap)  # kept until `llama_free`: llama.cpp calls it
    params.cb_eval = callback
    context = _symbol(api, "llama_init_from_model")(llm.model, params)
    if not context:
        raise LayerReadError("context", "llama_init_from_model")
    try:
        tokens = (api.llama_token * len(ids))(*ids)  # named: the batch only points to it
        code = api.llama_decode(context, api.llama_batch_get_one(tokens, len(ids)))
        if tap.error is not None:
            raise tap.error
        if tap.stopped or cancel.cancelled:
            return None
        if code:
            raise LayerReadError("context", f"llama_decode {code}")
        if missing := tap.missing():
            raise LayerReadError("interface", missing[0])
        pointer = api.llama_get_logits_ith(context, -1)
        if not pointer:
            raise LayerReadError("interface", "llama_get_logits_ith")
        return tap, np.ctypeslib.as_array(pointer, (weights.vocabulary,)).copy()
    finally:
        api.llama_free(context)
        del callback


def read_layers(
    llm: Any,
    weights: Weights,
    ids: Sequence[int],
    cancel: CancelToken,
    *,
    api: Any,
    lib: Any,
) -> Reading | None:
    """The readings of `ids` in the model `llm` (a `llama_cpp.Llama`) holds, `weights` read from
    its file; `None` once `cancel` is set. Raises `LayerReadError` when a check fails."""
    if not 1 <= len(ids) <= TOKEN_LIMIT:
        raise ValueError(f"1 to {TOKEN_LIMIT} tokens")
    if api.llama_vocab_n_tokens(api.llama_model_get_vocab(llm.model)) != weights.vocabulary:
        raise LayerReadError("file", "vocabulary")
    decoded = _decode(llm, weights, ids, cancel, api, lib)
    if decoded is None:
        return None
    tap, logits = decoded
    start = weights.rows(weights.embeddings, int(ids[-1]), 1)[0] * weights.embedding_scale
    names = [f"{kind}-{n}" for n in range(weights.layers) for kind in ("ffn_inp", "l_out")]
    sheets = np.stack([start, *(tap.sheets[name] for name in names)]).astype(np.float32)
    attention = np.stack([tap.attention[f"kq_soft_max-{n}"] for n in range(weights.layers)])
    if not all(np.isfinite(values).all() for values in (sheets, attention, logits)):
        raise LayerReadError("mismatch", "values not finite")
    if np.abs(attention.sum(1) - 1).max() > MAX_LOOK_GAP:
        raise LayerReadError("mismatch", "look")

    normed = sheets / np.sqrt((sheets**2).mean(1, keepdims=True) + weights.epsilon) * weights.norm
    normed = as_engine_input(normed.astype(np.float32), weights.output.type_name).T
    scores = np.empty((weights.vocabulary, len(sheets)), np.float32)
    for first in range(0, weights.vocabulary, ROWS):
        if cancel.cancelled:
            return None
        count = min(ROWS, weights.vocabulary - first)
        scores[first : first + count] = weights.rows(weights.output, first, count) @ normed
    scores /= weights.logit_scale
    if not np.isfinite(scores).all():
        raise LayerReadError("mismatch", "scores not finite")

    real = _softmax(logits)
    gap = float(np.abs(_softmax(scores[:, -1]) - real).max())
    if not gap <= MAX_GAP:
        raise LayerReadError("mismatch", f"last reading {gap:.4f} away")
    output = _top(real)
    kept = [token for token, _ in output]
    frames = []
    for column in range(len(sheets)):  # one position at a time: all at once would weigh 150 MB
        probs = _softmax(scores[:, column])
        frames.append(Frame(_top(probs), [float(p) for p in probs[kept]]))
    return Reading(
        output,
        frames,
        [[round(float(x), 2) + 0.0 for x in sheet[:NUMBERS]] for sheet in sheets],
        [[float(a) for a in row] for row in attention],
        gap,
    )
