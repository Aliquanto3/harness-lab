"""Chooses the witness model's file and records the measures of the LLM workshop's
« Transformation » step (lot S, S2).

    uv run --with gguf python scripts/record_llm_transformation.py [--models-dir DIR]
        [--measures FILE] [--dry-run]

Measures Granite 4 350M in BF16 (the reference), Q8_0 and Q4_K_M on three sentences, keeps the
lightest file that meets the rule of the lot's SPEC (`judge`), then writes
`content/llm_transformation.json` and the `[llm_lab.witness]` table of `harness-lab.toml`.
Nothing is written when a file's reading after the last layer is not the engine's real output
(`MAX_LENS_GAP`), nor when no file meets the rule.

Runs outside the application: it reads the hidden states through llama.cpp's `cb_eval`, which
HarnessLab never does. Missing files are downloaded into `--models-dir` (a temporary folder,
deleted at the end, by default), at a pinned revision, their sha256 checked. Each file is
measured in its own process, so that its memory is its own.
"""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "content" / "llm_transformation.json"
TOML = ROOT / "harness-lab.toml"

REPO = "ibm-granite/granite-4.0-350m-GGUF"
REVISION = "b8208a86a58427e1739265318028eb5895b74bf2"
LICENSE = "Apache-2.0"
REFERENCE = "BF16"
# The order of the choice: the lightest first (SPEC, « Modèle témoin »).
CHOICE = ("Q4_K_M", "Q8_0")
FILES: dict[str, dict[str, Any]] = {
    "Q4_K_M": {
        "path": "granite-4.0-350m-Q4_K_M.gguf",
        "size": 236985760,
        "sha256": "771c588a49607f274a2bba3185733607ebe6f74b996ab90e2d6bee0d98bcec52",
    },
    "Q8_0": {
        "path": "granite-4.0-350m-Q8_0.gguf",
        "size": 378138016,
        "sha256": "9595dafb4ed15aa02512c8ea26188744192a6f09530eae0a2747bd3ada96cd36",
    },
    "BF16": {
        "path": "granite-4.0-350m-bf16.gguf",
        "size": 708439456,
        "sha256": "431e956cac90a7e4d36a9b37bb086c413491c598bb51f90ada8e0c75d0219645",
    },
}

# `country`: the pieces of the country's name, once stripped of spaces and apostrophes.
PHRASES: list[dict[str, Any]] = [
    {
        "id": "france",
        "prompt": "La capitale de la France est la ville de",
        "country": ["France"],
        "answer": " Paris",
    },
    {
        "id": "italy",
        "prompt": "La capitale de l'Italie est la ville de",
        "country": ["It", "alie"],
        "answer": " Rome",
    },
    {
        "id": "spain",
        "prompt": "La capitale de l'Espagne est la ville de",
        "country": ["Esp", "agne"],
        "answer": " Madrid",
    },
]
CITY = " ville"
# The film's bars, in their order. A text that is not one token of the model is refused.
FILM_GROUPS: dict[str, list[str]] = {
    "de": [" de"],
    "city": [" ville", " city", " cities", " City", " town", " towns", " ciudad"],
    "london": [" London"],
    "paris": [" Paris"],
    "rome": [" Rome"],
    "madrid": [" Madrid"],
}
CITY_NAMES = ("london", "paris", "rome", "madrid")
SIMILARITY: dict[str, list[str]] = {
    "Paris": ["France", "London", "Rome", "city", "bread", "dog"],
    "Monday": ["Tuesday", "London", "blue", "city", "dog", "bread"],
    "dog": ["cat", "king", "bread", "city", "London", "Monday"],
}

LAYERS = 28
FILM_POSITIONS = 2 * LAYERS + 1  # the start, then two gestures per layer
CANDIDATES = 5
NUMBERS = 6
KEY_LAYER = 27  # the layer the screens show: the SPEC's two effects are read there
MAX_LENS_GAP = 0.01  # 1 point, over the whole vocabulary
MAX_REFERENCE_GAP = 0.05  # 5 points
FALL_RATIO = 0.5  # « fait chuter »: under half of the real output, as the mock-up's red bar
THREADS = 4
SPEED_TOKENS = 64

WITNESS_START = (
    "# --- Modèle témoin de l'atelier LLM (écrit par scripts/record_llm_transformation.py)"
)
WITNESS_END = "# --- Fin du modèle témoin"


class RecordError(RuntimeError):
    """A measure that must not be written, or a file that is not the expected one."""


# ---------- Pure part: reading, choice, document ----------


def softmax(logits: np.ndarray) -> np.ndarray:
    e = np.exp(logits - logits.max())
    return e / e.sum()


def as_engine_input(values: np.ndarray, weight_type: str) -> np.ndarray:
    """`values` rounded to 8 bits as llama.cpp does before it multiplies them by quantized
    weights: blocks of 256 for the `K` types, of 32 for Q8_0. Without it, the reading of
    Q4_K_M is up to 1.35 points away from the engine's output; with it, less than 0.01."""
    if weight_type == "BF16":
        return values
    if weight_type == "Q8_0":
        size = 32
    elif weight_type.endswith("_K"):
        size = 256
    else:
        raise RecordError(f"weights of type {weight_type}: rounding unknown")
    blocks = values.reshape(-1, size)
    largest = blocks[np.arange(len(blocks)), np.abs(blocks).argmax(1)][:, None]
    step = np.where(largest == 0, 1, largest / (127 if size == 32 else -127))
    return (np.clip(np.rint(blocks / step), -127, 127) * step).reshape(-1).astype(np.float32)


def judge(reference: dict[str, Any], candidate: dict[str, Any]) -> list[str]:
    """What `candidate` fails in the SPEC's rule, one line each; empty: it can be kept."""
    failures = []
    for ref, got in zip(reference["phrases"], candidate["phrases"], strict=True):
        name = got["id"]
        first, p = got["output"][0]
        ref_first, ref_p = ref["output"][0]
        if first != ref_first:
            failures.append(f"{name}: first token {first!r}, {ref_first!r} in the reference")
        elif round(abs(p - ref_p), 4) > MAX_REFERENCE_GAP:
            failures.append(f"{name}: {first!r} at {p:.4f}, {ref_p:.4f} in the reference")
        hidden = got["hidden"]["country"][KEY_LAYER - 1]["answer"]
        if hidden >= FALL_RATIO * got["answer_output"]:
            failures.append(
                f"{name}: country hidden at layer {KEY_LAYER}, the answer stays at {hidden:.4f}"
                f" ({got['answer_output']:.4f} with nothing hidden)"
            )
        if name == "italy":
            layer = got["layers"][KEY_LAYER - 1]
            before, after = layer["after_look"][0][0], layer["after_compute"][0][0]
            if before == got["answer"] or after != got["answer"]:
                failures.append(
                    f"italy: layer {KEY_LAYER} reads {before!r} after the look and {after!r}"
                    f" after the computation; {got['answer']!r} must take the lead there"
                )
    return failures


def choose(measures: dict[str, dict[str, Any]]) -> tuple[str | None, dict[str, list[str]]]:
    """The first file of `CHOICE` that meets the rule (`None`: none does), and the failures of
    each."""
    failures = {q: judge(measures[REFERENCE], measures[q]) for q in CHOICE}
    return next((q for q in CHOICE if not failures[q]), None), failures


def key_layers(phrase: dict[str, Any]) -> dict[str, int]:
    """The layers the film slows down on. `cities`: the first whose computation puts a city's
    name in front of the film's other bars. `decisive`: where hiding the country leaves the
    answer at its lowest."""
    cities = next(
        n
        for n in range(1, LAYERS + 1)
        if max(g := phrase["film"][2 * n]["groups"], key=g.__getitem__) in CITY_NAMES
    )
    answers = [h["answer"] for h in phrase["hidden"]["country"]]
    return {"cities": cities, "decisive": answers.index(min(answers)) + 1}


def build_document(quantization: str, measure: dict[str, Any], today: str) -> dict[str, Any]:
    """The JSON S9 and S10 read, from the measure of the kept file."""
    file = FILES[quantization]
    return {
        "model": {
            "id": witness_id(quantization),
            "name": "Granite 4.0 350M",
            "repository": REPO,
            "revision": REVISION,
            "quantization": quantization,
            **measure["model"],
        },
        "file": file["path"],
        "sha256": file["sha256"],
        "llama_cpp_python": measure["llama_cpp_python"],
        "date": today,
        "film_groups": FILM_GROUPS,
        "phrases": [{**p, "key_layers": key_layers(p)} for p in measure["phrases"]],
        "similarity": measure["similarity"],
    }


def _require(condition: bool, what: str) -> None:
    if not condition:
        raise RecordError(what)


def _check_candidates(rows: list[list[Any]], where: str) -> None:
    _require(len(rows) == CANDIDATES, f"{where}: {CANDIDATES} candidates")
    probs = [p for _, p in rows]
    _require(all(0 <= p <= 1 for p in probs), f"{where}: probabilities between 0 and 1")
    _require(probs == sorted(probs, reverse=True), f"{where}: the most probable first")
    _require(sum(probs) <= 1.001, f"{where}: probabilities add up to 1 at most")


def validate(document: dict[str, Any]) -> None:
    """Raises `RecordError` on a document S9 and S10 could not read."""
    for key in ("model", "file", "sha256", "llama_cpp_python", "date"):
        _require(bool(document.get(key)), f"header: {key} is missing")
    _require(document["model"]["layers"] == LAYERS, f"model: {LAYERS} layers")
    _require([p["id"] for p in document["phrases"]] == [p["id"] for p in PHRASES], "phrases: ids")
    for phrase in document["phrases"]:
        name, count = phrase["id"], len(phrase["tokens"])
        _require("".join(phrase["tokens"]).strip() == phrase["prompt"], f"{name}: tokens")
        for key in ("country_tokens", "city_tokens"):
            places = phrase[key]
            _require(bool(places) and all(0 < i < count - 1 for i in places), f"{name}: {key}")
        _require(len(phrase["layers"]) == LAYERS, f"{name}: {LAYERS} layers")
        for n, layer in enumerate(phrase["layers"], 1):
            where = f"{name}, layer {n}"
            attention = layer["attention"]
            _require(len(attention) == count, f"{where}: one attention per token")
            _require(all(0 <= a <= 1 for a in attention), f"{where}: attention from 0 to 1")
            _require(abs(sum(attention) - 1) <= 0.002, f"{where}: attention adds up to 1")
            _check_candidates(layer["after_look"], f"{where}, after_look")
            _check_candidates(layer["after_compute"], f"{where}, after_compute")
            for step in ("before_look", "after_look", "after_compute"):
                numbers = layer["numbers"][step]
                _require(
                    len(numbers) == NUMBERS and all(math.isfinite(x) for x in numbers),
                    f"{where}: {NUMBERS} numbers",
                )
        for what in ("country", "city"):
            _require(len(phrase["hidden"][what]) == LAYERS, f"{name}: hidden {what}")
            for n, row in enumerate(phrase["hidden"][what], 1):
                _check_candidates(row["candidates"], f"{name}, {what} hidden at {n}")
                _require(0 <= row["answer"] <= 1, f"{name}, {what} hidden at {n}: answer")
        _check_candidates(phrase["output"], f"{name}, output")
        _require(len(phrase["film"]) == FILM_POSITIONS, f"{name}: {FILM_POSITIONS} positions")
        for k, frame in enumerate(phrase["film"]):
            where = f"{name}, film {k}"
            _require(list(frame["groups"]) == list(FILM_GROUPS), f"{where}: groups")
            values = [*frame["groups"].values(), frame["others"]]
            _require(all(0 <= v <= 1 for v in values), f"{where}: values from 0 to 1")
            _require(abs(sum(values) - 1) <= 0.001, f"{where}: values add up to 1")
            _require(0 <= frame["top"][1] <= 1, f"{where}: top")
        _require(all(1 <= n <= LAYERS for n in phrase["key_layers"].values()), f"{name}: keys")
    _require(set(document["similarity"]) == set(SIMILARITY), "similarity: words")
    for word, rows in document["similarity"].items():
        values = [v for _, v in rows]
        _require(all(-1 <= v <= 1 for v in values), f"similarity {word}: from -1 to 1")
        _require(values == sorted(values, reverse=True), f"similarity {word}: closest first")


def dumps(document: dict[str, Any]) -> str:
    """JSON with one line per layer, per hidden row and per film position: a readable diff."""

    def flat(value: Any) -> str:
        return json.dumps(value, ensure_ascii=False)

    def write(value: Any, depth: int) -> str:
        pad = "  " * depth
        if isinstance(value, dict) and depth < 4 and len(flat(value)) > 96:
            rows = [f"{pad}  {flat(k)}: {write(v, depth + 1)}" for k, v in value.items()]
            return "{\n" + ",\n".join(rows) + f"\n{pad}}}"
        if isinstance(value, list) and any(isinstance(v, dict) for v in value):
            rows = [f"{pad}  {write(v, depth + 1)}" for v in value]
            return "[\n" + ",\n".join(rows) + f"\n{pad}]"
        return flat(value)

    return write(document, 0) + "\n"


def witness_id(quantization: str) -> str:
    return f"granite-4.0-350m-{quantization.lower()}"


def file_url(quantization: str) -> str:
    return f"https://huggingface.co/{REPO}/resolve/{REVISION}/{FILES[quantization]['path']}"


def witness_table(quantization: str) -> str:
    file = FILES[quantization]
    return f"""{WITNESS_START}
# Le petit modèle de l'onglet LLM, le même du début à la fin, à côté du modèle actif. Sa
# quantification vient des mesures : relancer le script plutôt que changer ces valeurs, car
# content/llm_transformation.json décrit exactement ce fichier.
[llm_lab.witness]
id = "{witness_id(quantization)}"
label_text = "Granite 4.0 350M (IBM, GGUF {quantization})"
license = "{LICENSE}"
# Relatif au dossier des modèles, à la racine comme les modèles de l'installateur.
load_path = "{file["path"]}"
files = [
    {{ url = "{file_url(quantization)}", path = "{file["path"]}", size = {file["size"]}, \
sha256 = "{file["sha256"]}" }},
]
{WITNESS_END}
"""


def with_witness(toml: str, quantization: str) -> str:
    """`toml` with the witness's table: replaced between its two marks, else added at the end."""
    table = witness_table(quantization)
    start = toml.find(WITNESS_START)
    if start < 0:
        return toml.rstrip("\n") + "\n\n" + table
    end = toml.find(WITNESS_END, start)
    if end < 0:
        raise RecordError("harness-lab.toml: the end mark of the witness's table is missing")
    return toml[:start] + table + toml[end + len(WITNESS_END) :].removeprefix("\n")


# ---------- Measure of one file (its own process) ----------


class _Tensor(ctypes.Structure):
    """The head of `ggml_tensor`: what the callback needs to read its shape."""

    _fields_ = [
        ("type", ctypes.c_int),
        ("buffer", ctypes.c_void_p),
        ("ne", ctypes.c_int64 * 4),
        ("nb", ctypes.c_size_t * 4),
    ]


def ggml_base(folder: Path) -> Path:
    """`ggml-base`, shipped next to llama.cpp: a `.dll`, a `.so` or a `.dylib`."""
    for name in ("ggml-base.dll", "libggml-base.so", "libggml-base.dylib"):
        if (folder / name).is_file():
            return folder / name
    raise RecordError(f"ggml-base not found in {folder}")


class Probe:
    """llama.cpp on one file, its hidden states read (and one attention cut) on the way."""

    WANTED = ("l_out-", "ffn_inp-", "kq_soft_max-")

    def __init__(self, path: Path) -> None:
        import llama_cpp
        from gguf import GGUFReader
        from gguf.quants import dequantize

        self.api = llama_cpp
        self.llama = llama_cpp.Llama(str(path), n_ctx=512, n_threads=THREADS, verbose=False)
        lib = ctypes.CDLL(str(ggml_base(Path(llama_cpp.__file__).parent / "lib")))
        lib.ggml_get_name.restype = ctypes.c_char_p
        lib.ggml_get_name.argtypes = [ctypes.c_void_p]
        for call in (lib.ggml_backend_tensor_get, lib.ggml_backend_tensor_set):
            call.restype = None
            call.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t]
        self.lib = lib

        reader = GGUFReader(str(path))
        tensors = {t.name: t for t in reader.tensors}
        if "output.weight" in tensors:
            raise RecordError("the output weights are not tied to the embeddings")

        def weights(name: str) -> np.ndarray:
            t = tensors[name]
            return dequantize(t.data, t.tensor_type).astype(np.float32)

        def field(name: str) -> Any:
            arch = reader.fields["general.architecture"].contents()
            return reader.fields[f"{arch}.{name}"].contents()

        self.embeddings = weights("token_embd.weight").reshape(self.llama.n_vocab(), -1)
        self.weight_type = tensors["token_embd.weight"].tensor_type.name
        self.norm = weights("output_norm.weight").reshape(-1)
        self.epsilon = field("attention.layer_norm_rms_epsilon")
        self.logit_scale = field("logit_scale")
        self.embedding_scale = field("embedding_scale")
        self.info = {
            "layers": field("block_count"),
            "heads": field("attention.head_count"),
            "width": self.embeddings.shape[1],
            "vocabulary": self.embeddings.shape[0],
        }
        if self.info["layers"] != LAYERS:
            raise RecordError(f"{self.info['layers']} layers, {LAYERS} expected")

        self.states: dict[str, np.ndarray] = {}
        self.cut: tuple[int, list[int]] | None = None
        self.count = 0
        params = llama_cpp.llama_context_default_params()
        params.n_ctx = 512
        params.n_threads = params.n_threads_batch = THREADS
        params.flash_attn_type = llama_cpp.LLAMA_FLASH_ATTN_TYPE_DISABLED
        self._callback = type(params.cb_eval)(self._on_tensor)  # kept: llama.cpp calls it
        params.cb_eval = self._callback
        self.error: BaseException | None = None
        self.context = llama_cpp.llama_init_from_model(self.llama.model, params)
        if not self.context:
            raise RecordError("llama.cpp could not create the context")

    def _on_tensor(self, tensor: int, ask: bool, _data: int) -> bool:
        try:
            name = self.lib.ggml_get_name(tensor).decode()
            wanted = name.startswith(self.WANTED)
            if ask or not wanted:
                return wanted if ask else True
            shape = list(ctypes.cast(tensor, ctypes.POINTER(_Tensor)).contents.ne)
            values = np.empty(shape[::-1], np.float32)
            self.lib.ggml_backend_tensor_get(tensor, values.ctypes.data, 0, values.nbytes)
            if self.cut and name == f"kq_soft_max-{self.cut[0] - 1}":
                last = values[..., self.count - 1, :]  # a view: the last token's attention
                last[..., self.cut[1]] = 0
                last /= np.maximum(last.sum(-1, keepdims=True), 1e-9)
                self.lib.ggml_backend_tensor_set(tensor, values.ctypes.data, 0, values.nbytes)
            self.states[name] = values
            return True
        except BaseException as exc:  # noqa: BLE001 - ctypes would swallow it
            self.error = exc
            return False

    def run(self, ids: list[int], cut: tuple[int, list[int]] | None = None) -> np.ndarray:
        """The engine's real probabilities after `ids`. `cut`: a layer (from 1) and the tokens
        the last one no longer looks at there, the rest of its attention brought back to 1."""
        api = self.api
        self.states.clear()
        self.cut, self.count = cut, len(ids)
        api.llama_memory_clear(api.llama_get_memory(self.context), True)
        tokens = (api.llama_token * len(ids))(*ids)  # named: the batch only points to it
        code = api.llama_decode(self.context, api.llama_batch_get_one(tokens, len(ids)))
        if self.error:
            raise self.error
        if code:
            raise RecordError(f"llama_decode returned {code}")
        logits = api.llama_get_logits_ith(self.context, -1)
        return softmax(np.ctypeslib.as_array(logits, (self.info["vocabulary"],)).astype(np.float64))

    def state(self, name: str) -> np.ndarray:
        """The last token's sheet at this point of the computation."""
        return self.states[name].reshape(-1, self.info["width"])[-1].copy()

    def attention(self, layer: int) -> np.ndarray:
        """What the last token looks at in `layer` (from 1), the mean of the heads."""
        heads = self.states[f"kq_soft_max-{layer - 1}"].reshape(self.info["heads"], self.count, -1)
        return heads[:, -1, : self.count].mean(0)

    def read(self, sheet: np.ndarray) -> np.ndarray:
        """The sheet read as the last layer's is: normalised, compared with every token."""
        normed = sheet / np.sqrt((sheet * sheet).mean() + self.epsilon) * self.norm
        normed = as_engine_input(normed, self.weight_type)
        return softmax((self.embeddings @ normed / self.logit_scale).astype(np.float64))

    def text(self, token: int) -> str:
        return self.llama.detokenize([int(token)], special=True).decode("utf-8", "replace")

    def one_token(self, text: str) -> int:
        ids = self.llama.tokenize(text.encode(), add_bos=False, special=False)
        if len(ids) != 1:
            raise RecordError(f"{text!r} is not one token")
        return ids[0]

    def top(self, probs: np.ndarray, count: int = CANDIDATES) -> list[list[Any]]:
        return [[self.text(i), round(float(probs[i]), 4)] for i in np.argsort(-probs)[:count]]


def _numbers(sheet: np.ndarray) -> list[float]:
    return [round(float(x), 2) + 0.0 for x in sheet[:NUMBERS]]


def measure_phrase(probe: Probe, spec: dict[str, Any]) -> dict[str, Any]:
    ids = probe.llama.tokenize(spec["prompt"].encode(), add_bos=True, special=False)
    tokens = [probe.text(i) for i in ids]
    country = [i for i, t in enumerate(tokens) if t.strip(" '") in spec["country"]]
    if [tokens[i].strip(" '") for i in country] != spec["country"]:
        raise RecordError(f"{spec['id']}: country not found in {tokens}")
    city = [tokens.index(CITY)]
    answer = probe.one_token(spec["answer"])
    groups = {g: [probe.one_token(t) for t in texts] for g, texts in FILM_GROUPS.items()}

    def frame(probs: np.ndarray) -> dict[str, Any]:
        values = {g: float(probs[members].sum()) for g, members in groups.items()}
        return {
            "groups": {g: round(v, 4) for g, v in values.items()},
            "others": round(max(0.0, 1 - sum(values.values())), 4),
            "top": probe.top(probs, 1)[0],
        }

    real = probe.run(ids)
    before = probe.embeddings[ids[-1]] * probe.embedding_scale
    film = [frame(probe.read(before))]
    layers = []
    for n in range(1, LAYERS + 1):
        look, compute = probe.state(f"ffn_inp-{n - 1}"), probe.state(f"l_out-{n - 1}")
        after_look, after_compute = probe.read(look), probe.read(compute)
        layers.append(
            {
                "attention": [round(float(a), 4) for a in probe.attention(n)],
                "after_look": probe.top(after_look),
                "after_compute": probe.top(after_compute),
                "numbers": {
                    "before_look": _numbers(before),
                    "after_look": _numbers(look),
                    "after_compute": _numbers(compute),
                },
            }
        )
        film += [frame(after_look), frame(after_compute)]
        before = compute
    gap = float(np.abs(after_compute - real).max())

    hidden: dict[str, list[dict[str, Any]]] = {}
    for what, places in (("country", country), ("city", city)):
        hidden[what] = []
        for n in range(1, LAYERS + 1):
            probs = probe.run(ids, (n, places))
            hidden[what].append(
                {"candidates": probe.top(probs), "answer": round(float(probs[answer]), 4)}
            )
    probe.llama.reset()
    probe.llama.eval(ids)
    logits = probe.api.llama_get_logits_ith(probe.llama.ctx, -1)
    default = softmax(np.ctypeslib.as_array(logits, (len(real),)).astype(np.float64))
    return {
        "id": spec["id"],
        "prompt": spec["prompt"],
        "answer": spec["answer"],
        "tokens": tokens,
        "country_tokens": country,
        "city_tokens": city,
        "layers": layers,
        "hidden": hidden,
        "output": probe.top(real),
        "answer_output": round(float(real[answer]), 4),
        "film": film,
        # Read by the report only, removed from the document.
        "_lens_gap": gap,
        "_default_engine": probe.top(default),
    }


def measure_similarity(probe: Probe) -> dict[str, list[list[Any]]]:
    def sheet(word: str) -> np.ndarray:
        v = probe.embeddings[probe.one_token(" " + word)]
        return v / np.linalg.norm(v)

    return {
        word: sorted(
            ([o, round(float(sheet(word) @ sheet(o)), 2)] for o in others), key=lambda r: -r[1]
        )
        for word, others in SIMILARITY.items()
    }


def measure_cost(path: Path) -> dict[str, float]:
    """Memory and speed as HarnessLab would run the file: no callback, no unfolded table."""
    import llama_cpp
    import psutil

    process = psutil.Process()
    base = process.memory_info().rss
    llama = llama_cpp.Llama(str(path), n_ctx=512, n_threads=THREADS, verbose=False)
    ids = llama.tokenize(PHRASES[0]["prompt"].encode(), add_bos=True, special=False)
    speeds = []
    for _ in range(3):
        llama.reset()
        llama.eval(ids)
        started = time.perf_counter()
        for _ in range(SPEED_TOKENS):
            llama.eval([llama.sample(temp=0.0)])
        speeds.append(SPEED_TOKENS / (time.perf_counter() - started))
    memory = process.memory_info().rss - base
    llama.close()
    return {"memory_mb": round(memory / 1e6), "tokens_per_s": round(sorted(speeds)[1], 1)}


def measure_file(path: Path) -> dict[str, Any]:
    import llama_cpp

    cost = measure_cost(path)
    probe = Probe(path)
    return {
        "llama_cpp_python": llama_cpp.__version__,
        "model": probe.info,
        "phrases": [measure_phrase(probe, spec) for spec in PHRASES],
        "similarity": measure_similarity(probe),
        "_cost": cost,
    }


# ---------- Command ----------


def file_sha256(path: Path) -> str:
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def check_files(folder: Path) -> None:
    for file in FILES.values():
        if file_sha256(folder / file["path"]) != file["sha256"]:
            raise RecordError(f"{file['path']}: unexpected sha256")


def fetch(folder: Path) -> None:
    """The missing files of `FILES`, then every sha256 checked, already there or not."""
    from harness_lab import config
    from harness_lab.net.guard import install

    install(config.load_config().allowed_hosts)  # AD-15
    from harness_lab.models import download
    from harness_lab.models.engine import CancelToken

    files = [config.ModelFile(url=file_url(q), **f) for q, f in FILES.items()]
    missing = download.missing_files(files, folder)
    if missing:
        size = sum(f.size for f in missing) / 1e6
        print(f"Downloading {len(missing)} file(s), {size:.0f} MB, into {folder}", flush=True)
        download.download_files(missing, folder, CancelToken(), lambda done, total: None)
    check_files(folder)


def without_private(value: Any) -> Any:
    """The measure without its `_…` keys, which only the report reads."""
    if isinstance(value, dict):
        return {k: without_private(v) for k, v in value.items() if not k.startswith("_")}
    return [without_private(v) for v in value] if isinstance(value, list) else value


def check_lens(measures: dict[str, dict[str, Any]]) -> None:
    for quantization, measure in measures.items():
        for phrase in measure["phrases"]:
            if phrase["_lens_gap"] > MAX_LENS_GAP:
                raise RecordError(
                    f"{quantization}, {phrase['id']}: the reading after layer {LAYERS} is"
                    f" {phrase['_lens_gap']:.4f} away from the engine's output"
                )


def summary(measures: dict[str, dict[str, Any]], failures: dict[str, list[str]]) -> str:
    lines = []
    for quantization, measure in measures.items():
        cost = measure["_cost"]
        lines.append(f"{quantization}: {cost['memory_mb']} MB, {cost['tokens_per_s']} tokens/s")
        for p in measure["phrases"]:
            layer = p["layers"][KEY_LAYER - 1]
            answers = [h["answer"] for h in p["hidden"]["country"]]
            lines.append(
                f"  {p['id']}: output {p['output'][:3]}, lens gap {p['_lens_gap']:.5f},"
                f" default engine {p['_default_engine'][:2]}\n"
                f"    layer {KEY_LAYER}: look {layer['after_look'][:3]},"
                f" compute {layer['after_compute'][:3]}\n"
                f"    country hidden at {KEY_LAYER}: {answers[KEY_LAYER - 1]}"
                f" (lowest at layer {answers.index(min(answers)) + 1})"
            )
        lines += [f"  REFUSED {f}" for f in failures.get(quantization, [])]
    return "\n".join(lines)


def write_both(texts: dict[Path, str]) -> None:
    """Writes every file, or none: all are written aside first, then put in place; when one
    cannot be, those already replaced get their former content back."""
    former = {path: path.read_bytes() if path.exists() else None for path in texts}
    aside = {path: path.with_name(path.name + ".tmp") for path in texts}
    replaced: list[Path] = []
    try:
        for path, text in texts.items():
            aside[path].write_text(text, encoding="utf-8", newline="\n")
        for path in texts:
            os.replace(aside[path], path)
            replaced.append(path)
    except OSError:
        for path in replaced:
            if (content := former[path]) is None:
                path.unlink()
            else:
                path.write_bytes(content)
        raise
    finally:
        for tmp in aside.values():
            tmp.unlink(missing_ok=True)


def conclude(
    measures: dict[str, dict[str, Any]], out: Path, toml_path: Path, dry_run: bool = False
) -> int:
    """Judges the measures, then writes both files, or neither."""
    kept, failures = choose(measures)
    print(summary(measures, failures))
    check_lens(measures)
    if kept is None:
        print("No file meets the rule: nothing written.", file=sys.stderr)
        return 1
    today = datetime.now(UTC).date().isoformat()
    document = build_document(kept, without_private(measures[kept]), today)
    validate(document)
    toml = with_witness(toml_path.read_text(encoding="utf-8"), kept)
    print(f"Kept: {kept}")
    if not dry_run:
        write_both({out: dumps(document), toml_path: toml})
        print(f"Written: {out.name}, {toml_path.name}")
    return 0


def record(folder: Path, args: argparse.Namespace) -> int:
    fetch(folder)
    measures = {}
    with tempfile.TemporaryDirectory() as tmp:
        for quantization in (REFERENCE, *reversed(CHOICE)):
            print(f"Measuring {quantization}", flush=True)
            result = Path(tmp) / f"{quantization}.json"
            model = folder / FILES[quantization]["path"]
            subprocess.run(
                [sys.executable, __file__, "--measure", str(model), str(result)], check=True
            )
            measures[quantization] = json.loads(result.read_text(encoding="utf-8"))
    if args.measures:
        args.measures.write_text(json.dumps(measures, ensure_ascii=False), encoding="utf-8")
    return conclude(measures, OUT, TOML, args.dry_run)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--models-dir", type=Path, help="keeps the files there (else temporary)")
    parser.add_argument("--measures", type=Path, help="also writes the raw measures there")
    parser.add_argument("--dry-run", action="store_true", help="measures and judges only")
    parser.add_argument("--measure", nargs=2, type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.measure:
        model, out = args.measure
        out.write_text(json.dumps(measure_file(model), ensure_ascii=False), encoding="utf-8")
        return 0
    with tempfile.TemporaryDirectory() as tmp:
        # Never the learner's data folder: nothing of it is read or written here.
        os.environ["HARNESS_LAB_DATA_DIR"] = str(Path(tmp) / "data")
        folder = args.models_dir or Path(tmp) / "models"
        folder.mkdir(parents=True, exist_ok=True)
        try:
            return record(folder, args)
        except RecordError as exc:
            print(f"{exc}: nothing written.", file=sys.stderr)
            return 1


if __name__ == "__main__":
    raise SystemExit(main())
