"""S24 bench: which models larger than the witness can read the learner's text, layer by layer.

Trial only: HarnessLab does not change. Each candidate goes through the very reader of S11
(`models/layer_reader.py`), then through the speed measure of the first trial
(`docs/retours-2026-12-29/essai-plusieurs-modeles.txt`: 4 threads, 512 tokens of window, the
callback active), so that its rate compares with the one of MiniCPM5 2B, measured there.

Only `download` uses the network: the publishers' own repositories, not gated, no token, every
file pinned to a commit and checked by size and sha256, through the project's downloader.

    uv run python tools/bench/larger_layer_model_bench.py download --models-dir DIR
    uv run python tools/bench/larger_layer_model_bench.py measure --models-dir DIR
    uv run python tools/bench/larger_layer_model_bench.py report

    uv run python tools/bench/larger_layer_model_bench.py \\
        measure ministral-3-3b --diagnose --models-dir DIR

`measure` runs one child process per model, one after the other, under the network guard and with
a temporary `HARNESS_LAB_DATA_DIR`. It stops when less than `MIN_FREE_BYTES` would stay free.
Every timed pass carries the share of the processor taken by the other programs: the best pass is
kept, and a loaded one can be told from a slow one.
"""

from __future__ import annotations

import argparse
import contextlib
import functools
import hashlib
import io
import json
import os
import platform
import re
import shutil
import statistics
import struct
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = ROOT / "tools" / "bench" / "results" / "2026-12-29-s24-modeles"
MIB = 1024**2
MIN_FREE_BYTES = 6 * 1024**3
WINDOW = 2048  # the witness's (`session/llm_witness.py`)
RATE_WINDOW, RATE_THREADS, RATE_TOKENS = 512, 4, 40  # those of the first trial
MIN_RATE_TOKENS = 10  # a shorter answer times nothing

# The admission rules of S24, as they are written.
MAX_GAP = 0.01
MIN_RATE = 8.0
OPEN_LICENSES = ("apache-2.0", "mit")

PHRASES = (
    ("La capitale de la France est la ville de", "Paris"),
    ("La capitale de l'Italie est la ville de", "Rome"),
    ("La capitale de l'Espagne est la ville de", "Madrid"),
)
RATE_PROMPTS = (
    "Le petit déjeuner est important parce que",
    "Pour bien préparer une réunion, il faut",
    "Il était une fois, dans un village de montagne,",
)
LONG_TEXT = (
    "Ce matin, la petite équipe du musée a rangé les vieux tableaux dans la réserve, puis elle a "
    "ouvert les fenêtres pour laisser entrer un peu d'air frais. Dehors, les enfants du quartier "
    "jouaient déjà près de la fontaine, pendant que le boulanger sortait ses premières fournées. "
    "Personne ne se doutait que la journée finirait sous un orage aussi violent."
)


@dataclass(frozen=True)
class Candidate:
    id: str
    label: str
    repo: str
    revision: str
    file: str
    size: int
    sha256: str
    license: str
    download: bool = True

    @property
    def url(self) -> str:
        return f"https://huggingface.co/{self.repo}/resolve/{self.revision}/{self.file}"


CANDIDATES = (
    Candidate(  # the reference: `[llm_lab.witness]`
        "granite-4.0-350m-q8_0",
        "Granite 4.0 350M (témoin)",
        "ibm-granite/granite-4.0-350m-GGUF",
        "b8208a86a58427e1739265318028eb5895b74bf2",
        "granite-4.0-350m-Q8_0.gguf",
        378138016,
        "9595dafb4ed15aa02512c8ea26188744192a6f09530eae0a2747bd3ada96cd36",
        "apache-2.0",
    ),
    Candidate(  # as `install.ps1` pins it
        "granite-4.0-1b",
        "Granite 4.0 1B",
        "ibm-granite/granite-4.0-1b-GGUF",
        "b27c2fe3f211b7f44e80fa620177aea371099aaa",
        "granite-4.0-1b-Q4_K_M.gguf",
        1023645440,
        "22ec0f9cc99a90185312de3c882c84e7bd6789bdd050389844380a01a831d7f1",
        "apache-2.0",
    ),
    Candidate(
        "granite-4.2-3b",
        "Granite 4.2 3B",
        "ibm-granite/granite-4.2-3b-GGUF",
        "c40945d71cd90f249a56985e8155551a9188dc30",
        "granite-4.2-3b-Q4_K_M.gguf",
        2244011552,
        "e0406663965846ae22a403456eb826ccce5f450840491f71952f18a7cb78e7d5",
        "apache-2.0",
    ),
    Candidate(
        "ministral-3-3b",
        "Ministral 3 3B Instruct",
        "mistralai/Ministral-3-3B-Instruct-2512-GGUF",
        "eb599d408350ea2bb60452cb86be7c7b2fc28227",
        "Ministral-3-3B-Instruct-2512-Q4_K_M.gguf",
        2147023008,
        "9ed150d4367e68df0ac8e1540f6ddc65b42d0ee26378329d1ecbca60f93fc5f8",
        "apache-2.0",
    ),
)


# ---------- pure logic ----------


def names_capital(top: str, continuation: str, capital: str) -> bool:
    """The first token is the capital or its beginning, and the text goes on with the capital as
    a whole word (« Madrid » may be cut in two tokens)."""
    first = top.strip()
    return (
        bool(first)
        and capital.startswith(first)
        and re.match(rf"\s*{re.escape(capital)}\b", continuation) is not None
    )


def failures(result: dict[str, Any]) -> list[str]:
    """The admission rules a measured candidate misses, in French; empty: admitted."""
    missed = []
    if result.get("diagnostic"):
        missed.append(f"diagnostic seulement ({result['diagnostic']})")
    if result["license"].lower() not in OPEN_LICENSES:
        missed.append(f"licence {result['license']}")
    if result.get("error"):
        missed.append(f"aucune lecture ({result['error']})")
        return missed
    reading = result["reading"]
    if reading["layers_read"] != result["model"]["layers"]:
        missed.append(f"{reading['layers_read']} couches lues sur {result['model']['layers']}")
    if reading["max_gap"] > MAX_GAP:
        missed.append(f"dernière lecture à {reading['max_gap'] * 100:.1f} points de la sortie")
    wrong = [p["capital"] for p in reading["phrases"] if not p["right"]]
    if wrong:
        missed.append(f"capitale manquée : {', '.join(wrong)}")
    if result["rate"]["best"] < MIN_RATE:
        missed.append(f"{result['rate']['best']:.1f} tokens/s")
    return missed


def best(passes: Sequence[dict[str, float]], key: str, *, highest: bool = False) -> dict[str, Any]:
    """The best pass, the median, and every pass with the load of the other programs."""
    values = [p[key] for p in passes]
    kept = (max if highest else min)(passes, key=lambda p: p[key])
    return {
        "best": kept[key],
        "others_cpu_at_best": kept["others_cpu"],
        "median": round(statistics.median(values), 3),
        "passes": list(passes),
    }


def problem(path: Path, size: int, sha256: str) -> str | None:
    """Why this file is not the pinned one, `None` when it is."""
    if not path.is_file():
        return f"fichier absent : {path}"
    if path.stat().st_size != size:
        return f"taille inattendue : {path} ({path.stat().st_size}, attendu {size})"
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != sha256:
            return f"sha256 inattendu : {path}"
    return None


# ---------- the measure, in a child process ----------


class Watch:
    """The memory of this process, sampled every 20 ms: its peaks since `reset`. The process
    ends at once when the PC has less than `floor` bytes left."""

    def __init__(self, floor: int) -> None:
        import psutil

        self._psutil, self._process = psutil, psutil.Process()
        self._lock = threading.Lock()
        self._floor = floor
        self.over = threading.Event()
        self.reset()
        self.lowest_free = psutil.virtual_memory().available
        threading.Thread(target=self._run, daemon=True).start()

    def now(self) -> tuple[int, int]:
        info = self._process.memory_info()
        return info.rss, getattr(info, "private", info.vms)

    def reset(self) -> None:
        with self._lock:
            self.peak = self.now()

    def _run(self) -> None:
        while not self.over.wait(0.02):
            now, free = self.now(), self._psutil.virtual_memory().available
            with self._lock:
                self.peak = max(self.peak[0], now[0]), max(self.peak[1], now[1])
            self.lowest_free = min(self.lowest_free, free)
            if free < self._floor:
                print(json.dumps({"error": f"mémoire libre : {free // MIB} Mo"}), flush=True)
                os._exit(3)

    def added(self, base: tuple[int, int]) -> dict[str, int]:
        """What is held now and the peak since `reset`, above `base`, in MB."""
        now = self.now()
        with self._lock:
            peak = max(self.peak[0], now[0]), max(self.peak[1], now[1])
        return {
            "rss_mb": (now[0] - base[0]) // MIB,
            "private_mb": (now[1] - base[1]) // MIB,
            "peak_rss_mb": (peak[0] - base[0]) // MIB,
            "peak_private_mb": (peak[1] - base[1]) // MIB,
        }


def timed(run: Callable[[], Any]) -> tuple[Any, float, float]:
    """`run()`, its seconds, and the share of the processor the other programs took meanwhile."""
    import psutil

    def busy() -> float:
        t = psutil.cpu_times()
        return sum(t) - t.idle - getattr(t, "iowait", 0.0)

    process, count = psutil.Process(), psutil.cpu_count() or 1
    before, own = busy(), sum(process.cpu_times()[:2])
    start = time.perf_counter()
    value = run()
    seconds = time.perf_counter() - start
    others = busy() - before - (sum(process.cpu_times()[:2]) - own)
    return value, seconds, round(max(0.0, others) / (count * seconds), 2)


@contextlib.contextmanager
def _trial_context(api: Any, lib: Any):
    """The first trial's conditions: every new context calls back on the three tensors of each
    layer, whole, as `essai-plusieurs-modeles.txt` does."""
    import numpy as np

    wanted = (b"l_out-", b"ffn_inp-", b"kq_soft_max-")

    def tap(tensor: int, ask: bool, _data: Any) -> bool:
        if not lib.ggml_get_name(tensor).startswith(wanted):
            return not ask
        if not ask:
            values = np.empty(lib.ggml_nbytes(tensor), np.uint8)
            lib.ggml_backend_tensor_get(tensor, values.ctypes.data, 0, values.nbytes)
        return True

    original = api.llama_context_default_params
    callback = type(original().cb_eval)(tap)

    def params() -> Any:
        value = original()
        value.cb_eval = callback
        return value

    api.llama_context_default_params = params
    try:
        yield
    finally:
        api.llama_context_default_params = original


def rates(path: Path, api: Any, lib: Any, passes: int) -> dict[str, Any]:
    """Tokens per second with the callback active: a pass is the three prompts of the trial."""
    with _trial_context(api, lib):
        llm = api.Llama(
            str(path),
            n_ctx=RATE_WINDOW,
            n_threads=RATE_THREADS,
            n_gpu_layers=0,
            verbose=False,
            flash_attn=False,
        )
        try:
            rows, sample = [], []
            for _ in range(passes):
                llm.set_seed(1)
                tokens = seconds = load = 0.0
                sample = []
                for prompt in RATE_PROMPTS:

                    def run(prompt: str = prompt) -> tuple[int, str]:
                        stream = llm(prompt, max_tokens=RATE_TOKENS, temperature=0.2, stream=True)
                        parts = [o["choices"][0]["text"] for o in stream]
                        return len(parts), "".join(parts)

                    (count, text), took, others = timed(run)
                    sample.append(prompt + " →" + text.replace("\n", "↵"))
                    if count >= MIN_RATE_TOKENS:
                        tokens, seconds, load = tokens + count, seconds + took, load + others * took
                if not seconds:
                    raise RuntimeError("no answer long enough to be timed")
                rows.append(
                    {
                        "tokens_per_s": round(tokens / seconds, 1),
                        "others_cpu": round(load / seconds, 2),
                    }
                )
            return best(rows, "tokens_per_s", highest=True) | {"sample": sample}
        finally:
            llm.close()


def refusal_of(path: Path, api: Any) -> str:
    """What llama.cpp logs when it refuses to load `path`."""
    log = io.StringIO()
    with contextlib.redirect_stderr(log), contextlib.suppress(ValueError):
        api.Llama(str(path), n_ctx=RATE_WINDOW, verbose=True).close()
    lines = [x for x in log.getvalue().splitlines() if "error loading model" in x]
    return lines[-1].rpartition("error loading model")[2].strip(": ") if lines else "sans raison"


def float_scores(source: Path, target: Path) -> None:
    """A copy of `source` whose `tokenizer.ggml.scores`, all zeros written as int32, says float32:
    four bytes change, no weight does. For `diagnose` only."""
    int32, float32 = struct.pack("<I", 5), struct.pack("<I", 6)
    key = b"tokenizer.ggml.scores"
    head = source.open("rb").read(64 * MIB)
    at = head.index(struct.pack("<Q", len(key)) + key) + 8 + len(key)
    kind, inner, count = struct.unpack_from("<IIQ", head, at)
    values = head[at + 16 : at + 16 + 4 * count]
    if (kind, inner) != (9, 5) or len(values) != 4 * count or any(values):
        raise ValueError("scores: an array of zeros in int32 was expected")
    shutil.copyfile(source, target)
    with target.open("r+b") as f:
        f.seek(at + 4)
        assert f.read(4) == int32
        f.seek(at + 4)
        f.write(float32)


def measure(
    path: Path, *, passes: int = 5, rate_passes: int = 3, floor: int = MIN_FREE_BYTES
) -> dict[str, Any]:
    """The model at `path` through the application's engine and S11's reader."""
    import llama_cpp

    from harness_lab.models.engine import CancelToken, LlamaCppEngine
    from harness_lab.models.gguf_meta import read_metadata
    from harness_lab.models.layer_reader import (
        LayerReadError,
        Weights,
        load_library,
        read_layers,
    )
    from harness_lab.session.llm_layers import lead_changes, settled

    watch = Watch(floor)
    lib = load_library(llama_cpp)
    base = watch.now()
    watch.reset()
    try:
        engine, load_s, load_cpu = timed(lambda: LlamaCppEngine(str(path), n_ctx=WINDOW))
    except ValueError:  # llama-cpp-python: « Failed to load model from file », without the cause
        watch.over.set()
        return {"error": f"chargement refusé, {refusal_of(path, llama_cpp)}"}
    out: dict[str, Any] = {
        "load": {"seconds": round(load_s, 2), "others_cpu": load_cpu},
        "memory": {"model": watch.added(base)},
    }
    try:
        header = read_metadata(path)
        arch = header["general.architecture"]
        llm = engine._llm
        out["header"] = {
            k: v
            for k, v in header.items()
            if k.startswith((f"{arch}.", "general.file_type", "general.architecture"))
            and not isinstance(v, list)
        }
        try:
            weights, weights_s, _ = timed(lambda: Weights(path, lib))
        except LayerReadError as exc:
            return out | {"error": str(exc)}
        out["model"] = {
            "architecture": arch,
            "layers": weights.layers,
            "heads": weights.heads,
            "width": weights.width,
            "vocabulary": weights.vocabulary,
            "table_type": weights.output.type_name,
            "embedding_type": weights.embeddings.type_name,
            "tied_table": weights.output == weights.embeddings,
            "bos": engine.adds_bos() is not None,
        }

        def ids_of(text: str) -> list[int]:  # as the session's `_step_context`
            bos = engine.adds_bos()
            return ([] if bos is None else [int(bos)]) + list(engine.tokenize(text))

        def shown(token: int) -> str:
            return engine.token_pieces([token])[0].decode("utf-8", "replace")

        def read(ids: Sequence[int]) -> Any:
            return read_layers(llm, weights, ids, CancelToken(), api=llama_cpp, lib=lib)

        before = watch.now()
        watch.reset()
        try:
            phrases, gaps, layers_read = [], [], weights.layers
            for text, capital in PHRASES:
                ids = ids_of(text)
                reading = read(ids)
                gaps.append(reading.gap)
                layers_read = min(layers_read, len(reading.attention))
                llm.reset()
                greedy = [t for t, _ in zip(llm.generate(ids, temp=0.0), range(6), strict=False)]
                continuation = b"".join(engine.token_pieces(greedy)).decode("utf-8", "replace")
                leads = [frame.top[0] for frame in reading.frames[2::2]]
                numbers = [token for token, _ in leads]
                top = shown(reading.output[0][0])
                phrases.append(
                    {
                        "capital": capital,
                        "tokens": len(ids),
                        "output": [[shown(t), round(p, 4)] for t, p in reading.output],
                        "continuation": continuation,
                        "right": names_capital(top, continuation, capital),
                        "gap": round(reading.gap, 6),
                        "settled": settled(numbers, reading.output[0][0]),
                        "lead_changes": lead_changes(numbers),
                        "leads": [[shown(t), round(p, 3)] for t, p in leads],
                    }
                )
            durations = {}
            for count in (20, 64):
                ids = ids_of(LONG_TEXT)[:count]
                if len(ids) != count:
                    raise RuntimeError(f"{len(ids)} tokens, {count} wanted")
                rows = []
                for _ in range(passes):
                    reading, seconds, others = timed(lambda ids=ids: read(ids))
                    gaps.append(reading.gap)
                    rows.append({"seconds": round(seconds, 3), "others_cpu": others})
                durations[str(count)] = best(rows, "seconds")
        except LayerReadError as exc:
            return out | {"error": str(exc)}
        out["memory"]["reading"] = watch.added(before)
        out["reading"] = {
            "header_s": round(weights_s, 2),
            "layers_read": layers_read,
            "positions": 2 * layers_read + 1,
            "max_gap": round(max(gaps), 6),
            "phrases": phrases,
            "seconds": durations,
        }
    finally:
        engine.close()
    out["rate"] = rates(path, llama_cpp, lib, rate_passes)
    watch.over.set()
    out["lowest_free_mb"] = watch.lowest_free // MIB
    return out


def _child(
    candidate: Candidate, models_dir: Path, passes: int, rate_passes: int, diagnose: bool
) -> int:
    from harness_lab import config
    from harness_lab.net.guard import install as install_guard

    install_guard(config.load_config().allowed_hosts)
    path = models_dir / candidate.file
    started = time.perf_counter()
    wrong = problem(path, candidate.size, candidate.sha256)
    if wrong:
        print(json.dumps({"error": wrong}))
        return 1
    sha_s = round(time.perf_counter() - started, 2)
    if diagnose:
        with tempfile.TemporaryDirectory(prefix="s24-", dir=models_dir) as folder:
            copy = Path(folder) / candidate.file
            float_scores(path, copy)
            result = measure(copy, passes=passes, rate_passes=rate_passes)
            result["diagnostic"] = "copie locale, type de tokenizer.ggml.scores corrigé"
    else:
        result = measure(path, passes=passes, rate_passes=rate_passes)
    print(json.dumps(result | {"sha256_s": sha_s}))
    return 0


# ---------- commands ----------


def download(models_dir: Path) -> None:
    from harness_lab.config import ModelFile
    from harness_lab.models.download import download_files, missing_files
    from harness_lab.models.engine import CancelToken

    models_dir.mkdir(parents=True, exist_ok=True)
    for c in CANDIDATES:
        file = ModelFile(url=c.url, path=c.file, size=c.size, sha256=c.sha256)
        if missing_files([file], models_dir):
            download_files([file], models_dir, CancelToken(), lambda done, total: None)
        wrong = problem(models_dir / c.file, c.size, c.sha256)
        print(f"{c.file} : {wrong or 'taille et sha256 vérifiés'}")


def run(candidate: Candidate, models_dir: Path, args: argparse.Namespace) -> dict[str, Any]:
    import psutil

    free = psutil.virtual_memory().available
    if free - 1.6 * candidate.size < MIN_FREE_BYTES:
        raise SystemExit(f"{candidate.label} : {free // MIB} Mo libres, mesure non lancée")
    command = [sys.executable, str(Path(__file__).resolve()), "child", candidate.id]
    command += ["--models-dir", str(models_dir)]
    command += ["--passes", str(args.passes), "--rate-passes", str(args.rate_passes)]
    command += ["--diagnose"] * args.diagnose + ["--no-mmap"] * args.no_mmap
    done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", timeout=1800)
    try:
        measured = json.loads(done.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        raise SystemExit(f"{candidate.label} : {done.returncode}\n{done.stderr[-2000:]}") from None
    if done.returncode:
        raise SystemExit(f"{candidate.label} : {measured.get('error')}")
    from importlib import metadata

    if args.no_mmap:
        measured["mmap"] = False
    return {
        "id": candidate.id,
        "label": candidate.label,
        "file": candidate.file,
        "url": candidate.url,
        "size": candidate.size,
        "sha256": candidate.sha256,
        "license": candidate.license,
        "date": date.today().isoformat(),
        "llama_cpp_python": metadata.version("llama-cpp-python"),
        "platform": platform.platform(),
        "processor": platform.processor(),
        "logical_cpus": os.cpu_count(),
        "free_before_mb": free // MIB,
    } | measured


def as_text(result: dict[str, Any]) -> str:
    """Indented JSON, the lists of numbers and words kept on one line."""
    text = json.dumps(result, ensure_ascii=False, indent=1)
    flat = re.sub(r"\[\n\s+([^\[\]{}]*?)\n\s+\]", _one_line, text)
    return re.sub(r"\],\n\s+\[", "], [", flat) + "\n"


def _one_line(match: re.Match[str]) -> str:
    return "[" + re.sub(r",\n\s+", ", ", match[1]) + "]"


def table(results: Sequence[dict[str, Any]]) -> str:
    """The report's table, in Markdown, one row per measured model."""
    lines = [
        "| Modèle | Couches | Architecture, table | 20 / 64 tokens | Tokens/s | "
        "Chargement | Mémoire du modèle (RSS / privée) | Lecture en plus, pic (RSS / privée) | "
        "Écart maximal | Sort |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        missed = failures(r)
        label = r["label"] + ", sans mmap" * (r.get("mmap") is False)
        fate = "écarté : " + " ; ".join(missed) if missed else "admis"
        if r.get("error"):
            lines.append(f"| {label} |" + " — |" * 8 + f" {fate} |")
            continue
        model, held, extra = r["model"], r["memory"]["model"], r["memory"]["reading"]
        seconds = r["reading"]["seconds"]
        lines.append(
            f"| {label} | {model['layers']} | {model['architecture']}, {model['table_type']} "
            f"| {seconds['20']['best']:.2f} s / {seconds['64']['best']:.2f} s "
            f"| {r['rate']['best']:.1f} | {r['load']['seconds']:.1f} s "
            f"| {held['peak_rss_mb']} / {held['peak_private_mb']} Mo "
            f"| {extra['peak_rss_mb']} / {extra['peak_private_mb']} Mo "
            f"| {r['reading']['max_gap'] * 100:.3f} point | {fate} |"
        )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("download", "measure", "report", "child"))
    parser.add_argument("ids", nargs="*", help="candidates (all by default)")
    parser.add_argument("--models-dir", type=Path)
    parser.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    parser.add_argument("--passes", type=int, default=5)
    parser.add_argument("--rate-passes", type=int, default=3)
    parser.add_argument(
        "--no-mmap",
        action="store_true",
        help="load without mapping the file (the application maps it): what memory it saves",
    )
    parser.add_argument(
        "--diagnose",
        action="store_true",
        help="measure a corrected copy (`float_scores`): never an admission",
    )
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    known = {c.id: c for c in CANDIDATES}
    if unknown := sorted(set(args.ids) - set(known)):
        parser.error(f"candidat inconnu : {', '.join(unknown)}")
    if args.command != "report" and args.models_dir is None:
        parser.error("--models-dir est obligatoire")
    if args.command == "child":
        if args.no_mmap:
            import llama_cpp

            llama_cpp.Llama = functools.partial(llama_cpp.Llama, use_mmap=False)
        return _child(
            known[args.ids[0]], args.models_dir, args.passes, args.rate_passes, args.diagnose
        )
    if args.command == "report":
        names = [c.id + end for c in CANDIDATES for end in ("", "-sans-mmap", "-diagnostic")]
        files = [args.results_dir / f"{name}.json" for name in names]
        print(table([json.loads(f.read_text("utf-8")) for f in files if f.is_file()]))
        return 0
    with tempfile.TemporaryDirectory(prefix="s24-") as data:
        os.environ["HARNESS_LAB_DATA_DIR"] = data
        if args.command == "download":
            download(args.models_dir)
            return 0
        args.results_dir.mkdir(parents=True, exist_ok=True)
        for candidate_id in args.ids or known:
            result = run(known[candidate_id], args.models_dir, args)
            name = candidate_id + "-diagnostic" * args.diagnose + "-sans-mmap" * args.no_mmap
            (args.results_dir / f"{name}.json").write_text(as_text(result), "utf-8")
            print(table([result]).splitlines()[-1], flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
