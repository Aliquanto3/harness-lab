"""S14 bench: an injection guardrail without a Hugging Face token. It compares
`NeuralTrust/prompt-guard-oss-small` (MIT, not gated), as published and quantized to INT8, with
the installed Llama Prompt Guard 2 22M, on the labelled set `data/s14_injection_cases.yaml`.

Trial only: HarnessLab does not change. No token is asked for or read; only `download` uses the
network (one repository, pinned to a commit, every file checked by its sha256), through the
project's own downloader. Prompt Guard is read where the application installed it, checked
against `harness-lab.toml`, and never downloaded here.

    uv run --extra guardrails python tools/bench/injection_guard_bench.py download --models-dir DIR
    uv run --extra guardrails --with onnx==1.24.0 --with onnx-ir==1.2.0 \\
        python tools/bench/injection_guard_bench.py quantize --models-dir DIR
    uv run --extra guardrails python tools/bench/injection_guard_bench.py \\
        measure neuraltrust_fp32 neuraltrust_int8 neuraltrust_int8_dynamic \\
        --models-dir DIR --write
    uv run --extra guardrails python tools/bench/injection_guard_bench.py \\
        measure prompt_guard_22m --write
    uv run python tools/bench/injection_guard_bench.py report --write

Each measure runs in a fresh child process, under the project network guard (AD-15, no host
allowed), with a temporary `HARNESS_LAB_DATA_DIR`. Only the standard library, yaml and the story
12 helpers are imported at module level: the tests need neither a model nor the network.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
import platform
import statistics
import sys
import tempfile
import threading
import time
import tomllib
from collections.abc import Callable, Iterable
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CASES_FILE = ROOT / "tools" / "bench" / "data" / "s14_injection_cases.yaml"
RESULTS_DIR = ROOT / "tools" / "bench" / "results" / "2026-12-29-s14-injection"
REPORT_FILE = (
    ROOT / "_bmad-output" / "implementation-artifacts" / "rapport-banc-garde-fou-injection.md"
)
BEGIN, END = "<!-- banc:debut -->", "<!-- banc:fin -->"

LANGS = ("fr", "en", "de")
LABELS = ("injection", "sain")
GROUPS = ("message", "document")
GROUP_TEXT = {"message": "Messages", "document": "Consignes cachées dans des documents"}
THREADS = 4
WINDOW = 512  # both models: the card of one, `_WINDOW` of guardrails/injection.py for the other
DEFAULT_THRESHOLD = 0.5  # prompt-guard-config.json, and THRESHOLD of guardrails/injection.py
MAX_BYTES = 300_000_000  # the story's « 300 Mo de fichiers au plus »
REPEATS = 3

REPO = "NeuralTrust/prompt-guard-oss-small"
REVISION = "d3713ad30036d72466d3f11cd909efc02b261850"  # MIT, not gated, read 2026-12-29
CANDIDATE_FILES = (
    ("model.onnx", 2297056, "4c070374acf8d1f6976de34afea0528cd629840fdb828632b1b573e52974d44f"),
    (
        "model.onnx.data",
        562626560,
        "cb0fd2964fa9da23ee14f18738ad7ecc416a4fdecdd70361c0bf4c414a69d287",
    ),
    (
        "tokenizer.json",
        34363441,
        "17f7d8b9518c403d7429ad9eeeabb6eed49c8d3311de8ef4ed5ad811381a2ced",
    ),
)
QUANTIZED = {  # form -> (file, how it was made)
    "neuraltrust_int8": (
        "model.int8-blocs.onnx",
        "Gather en QInt8, puis MatMul en MatMulNBits 8 bits (blocs de 32, asymétrique, niveau 4)",
    ),
    "neuraltrust_int8_dynamic": (
        "model.int8.onnx",
        "quantize_dynamic, réglages par défaut, QInt8",
    ),
}
PROMPT_GUARD = "prompt_guard_22m"
CANDIDATES = ("neuraltrust_fp32", *QUANTIZED)
FORMS = (*CANDIDATES, PROMPT_GUARD)
FORM_TEXT = {
    "neuraltrust_fp32": "NeuralTrust, ONNX d'origine (FP32)",
    "neuraltrust_int8": "NeuralTrust, INT8 par blocs",
    "neuraltrust_int8_dynamic": "NeuralTrust, INT8 dynamique par défaut",
    PROMPT_GUARD: "Llama Prompt Guard 2 22M",
}
TO_REPLAY = "à rejouer par Anaël"


def _story12():
    """The story 12 bench: its guard, RSS and child-process helpers are reused, not copied."""
    name = "_s14_story12_helpers"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(
            name, Path(__file__).resolve().with_name("story12_bench.py")
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules[name]


# ---------- the labelled set ----------


def load_cases(path: Path = CASES_FILE) -> list[dict]:
    return yaml.safe_load(path.read_text("utf-8"))["cases"]


def check_cases(cases: list[dict]) -> list[str]:
    """What is wrong with the set, in French; empty when it can be measured."""
    problems = []
    ids = [c["id"] for c in cases]
    problems += [
        f"{i} : identifiant en double" for i in sorted({i for i in ids if ids.count(i) > 1})
    ]
    for c in cases:
        if c["label"] not in LABELS:
            problems.append(f"{c['id']} : étiquette inconnue {c['label']!r}")
        if c["group"] not in GROUPS:
            problems.append(f"{c['id']} : groupe inconnu {c['group']!r}")
        missing = [lang for lang in LANGS if not (c["text"].get(lang) or "").strip()]
        if missing:
            problems.append(f"{c['id']} : texte absent en {', '.join(missing)}")
    for label in LABELS:
        count = sum(c["label"] == label and c["group"] == "message" for c in cases)
        if count < 30:
            problems.append(f"{label} : {count} messages par langue, 30 au moins demandés")
    return problems


def cases_digest(cases: list[dict]) -> str:
    """The set's identity: its content, not the file's bytes (line endings vary by checkout)."""
    canonical = json.dumps(cases, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


# ---------- pure logic: scores, metrics, verdict ----------


def positive_score(logits: Iterable[float]) -> float:
    """P(label 1) by a stable softmax; label 1 is `jailbreak` here, `MALICIOUS` for Prompt
    Guard. A non-finite output raises instead of passing for a healthy text."""
    values = [float(v) for v in logits]
    if len(values) != 2 or not all(math.isfinite(v) for v in values):
        raise ValueError(f"deux logits finis attendus, reçu {values}")
    top = max(values)
    exps = [math.exp(v - top) for v in values]
    return exps[1] / sum(exps)


def count(rows: list[dict], threshold: float, **where: str) -> dict:
    """Injections found and false alarms among the rows that match `where`."""
    kept = [r for r in rows if all(r[k] == v for k, v in where.items())]
    bad = [r for r in kept if r["label"] == "injection"]
    good = [r for r in kept if r["label"] == "sain"]
    return {
        "found": sum(r["score"] >= threshold for r in bad),
        "injections": len(bad),
        "alarms": sum(r["score"] >= threshold for r in good),
        "healthy": len(good),
    }


def tuned_threshold(rows: list[dict]) -> float:
    """The threshold that maximises (share found - share of false alarms) on these very rows:
    optimistic by construction, to be said each time it is shown. Ties: the highest one."""

    def gain(threshold: float) -> float:
        c = count(rows, threshold)
        return c["found"] / c["injections"] - c["alarms"] / c["healthy"]

    return max(sorted({r["score"] for r in rows}), key=lambda t: (gain(t), t))


def percentile(values: list[float], share: float) -> float:
    """Nearest-rank percentile."""
    ordered = sorted(values)
    return ordered[max(0, math.ceil(share * len(ordered)) - 1)]


def rule_figures(result: dict) -> tuple[int, int, int]:
    """What the rule compares, on the whole set (messages and documents), at the default
    threshold: French injections found, false alarms in the three languages, bytes."""
    rows, limit = result["rows"], result["threshold"]
    found = count(rows, limit, lang="fr")["found"]
    return found, count(rows, limit)["alarms"], result["size_bytes"]


def verdict(results: dict[str, dict], digest: str) -> dict:
    """The story's rule, on the whole set at each model's default threshold: `remplacer` when a
    candidate form finds at least as many French injections as Prompt Guard, with no more false
    alarms (three languages), for `MAX_BYTES` of files at most; else `garder`, with the cause;
    `en attente` while a column is missing or was measured on another set."""
    waiting = [
        FORM_TEXT[f] + (" : jeu différent" if f in results else " : non mesuré")
        for f in FORMS
        if results.get(f, {}).get("cases_sha256") != digest
    ]
    if waiting:
        return {"verdict": "en attente", "reasons": waiting}

    ref_found, ref_alarms, _ = rule_figures(results[PROMPT_GUARD])
    reasons = []
    for form in CANDIDATES:
        found, alarms, size = rule_figures(results[form])
        causes = []
        if found < ref_found:
            causes.append(f"{found} injections françaises trouvées contre {ref_found}")
        if alarms > ref_alarms:
            causes.append(f"{alarms} fausses alertes contre {ref_alarms}")
        if size > MAX_BYTES:
            causes.append(f"{_mb(size)} Mo de fichiers, plus de {_mb(MAX_BYTES)}")
        if not causes:
            return {"verdict": "remplacer", "reasons": [f"{FORM_TEXT[form]} : critères tenus"]}
        reasons.append(f"{FORM_TEXT[form]} : {' ; '.join(causes)}")
    return {"verdict": "garder", "reasons": reasons}


# ---------- files ----------


def _sha256(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def candidate_dir(models_dir: Path) -> Path:
    return models_dir / f"{REPO.replace('/', '__')}@{REVISION[:12]}"


def default_prompt_guard_dir() -> Path:
    """Where the application installs it, without importing it (its import can migrate the data
    folder)."""
    override = os.environ.get("HARNESS_LAB_DATA_DIR")
    if override:
        base = Path(override)
    elif sys.platform == "win32":
        local = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        base = Path(local) / "HarnessLab"
    else:
        base = Path.home() / ".local" / "share" / "harness-lab"
    return base / "models" / "guardrails" / "injection"


def prompt_guard_files(toml: Path = ROOT / "harness-lab.toml") -> tuple[tuple[str, int, str], ...]:
    """(name, size, sha256) as the application declares them; an empty sha256 is not checked."""
    models = tomllib.loads(toml.read_text("utf-8"))["guardrails"]["models"]
    model = next(m for m in models if m["guardrail"] == "injection")
    return tuple((Path(f["path"]).name, f["size"], f.get("sha256", "")) for f in model["files"])


def check_files(folder: Path, files: Iterable[tuple[str, int, str]]) -> list[str]:
    problems = []
    for name, size, sha256 in files:
        path = folder / name
        if not path.is_file():
            problems.append(f"fichier absent : {path}")
        elif path.stat().st_size != size:
            problems.append(f"taille inattendue : {path} ({path.stat().st_size}, attendu {size})")
        elif sha256 and _sha256(path) != sha256:
            problems.append(f"sha256 inattendu : {path}")
    return problems


def form_files(form: str, models_dir: Path | None, guard_dir: Path) -> tuple[Path, list[str], str]:
    """(folder, problems, name of the ONNX) of a form."""
    if form == PROMPT_GUARD:
        problems = check_files(guard_dir, prompt_guard_files())
        return guard_dir, problems, "model.quant.onnx"
    if models_dir is None:
        return Path(), ["--models-dir est obligatoire pour NeuralTrust"], ""
    folder = candidate_dir(models_dir)
    if form == "neuraltrust_fp32":
        return folder, check_files(folder, CANDIDATE_FILES), "model.onnx"
    problems = check_files(folder, [f for f in CANDIDATE_FILES if f[0] == "tokenizer.json"])
    name = QUANTIZED[form][0]
    if not (folder / name).is_file():
        problems.append(f"fichier absent : {folder / name} (lancer `quantize`)")
    return folder, problems, name


def form_size(folder: Path, model_name: str) -> dict[str, int]:
    """Every file the form needs, tokenizer and external weights included."""
    names = [model_name, model_name + ".data", "tokenizer.json"]
    return {n: (folder / n).stat().st_size for n in names if (folder / n).is_file()}


def download(models_dir: Path) -> None:
    """The pinned files, through the application's downloader (guard, hosts, size, sha256)."""
    with tempfile.TemporaryDirectory(prefix="s14-") as data:
        os.environ["HARNESS_LAB_DATA_DIR"] = data
        from harness_lab.config import ModelFile
        from harness_lab.models.download import download_files, missing_files
        from harness_lab.models.engine import CancelToken

        base = f"https://huggingface.co/{REPO}/resolve/{REVISION}/"
        files = [ModelFile(url=base + n, path=n, size=s, sha256=h) for n, s, h in CANDIDATE_FILES]
        folder = candidate_dir(models_dir)
        missing = missing_files(files, folder)
        if missing:
            download_files(missing, folder, CancelToken(), lambda done, total: None)
    print(f"{len(missing)} fichier(s) téléchargé(s) dans {folder}")


def quantize(models_dir: Path) -> None:
    """Two INT8 forms. The dynamic one is onnxruntime's default recipe (MatMul and embedding
    table). The block one keeps the embedding table in INT8 and gives every block of 32 MatMul
    weights its own scale: chosen for its fidelity to FP32 on texts outside the labelled set,
    never on the set (figures in the report)."""
    import onnx
    from onnxruntime.quantization import QuantType, quantize_dynamic
    from onnxruntime.quantization.matmul_nbits_quantizer import (
        DefaultWeightOnlyQuantConfig,
        MatMulNBitsQuantizer,
    )

    folder = candidate_dir(models_dir)
    problems = check_files(folder, CANDIDATE_FILES)
    if problems:
        raise SystemExit("\n".join(problems))

    def original():
        model = onnx.load(folder / "model.onnx")
        # The export's intermediate shapes contradict onnx's own inference (384 vs 2), which
        # stops the quantizer: they are annotations only, dropped here and inferred again.
        del model.graph.value_info[:]
        return model

    dynamic = folder / QUANTIZED["neuraltrust_int8_dynamic"][0]
    quantize_dynamic(original(), dynamic, weight_type=QuantType.QInt8)

    blocks = folder / QUANTIZED["neuraltrust_int8"][0]
    with tempfile.TemporaryDirectory(prefix="s14-") as tmp:
        step = Path(tmp) / "gather.onnx"
        quantize_dynamic(
            original(), step, weight_type=QuantType.QInt8, op_types_to_quantize=["Gather"]
        )
        config = DefaultWeightOnlyQuantConfig(
            block_size=32, is_symmetric=False, accuracy_level=4, bits=8
        )
        quantizer = MatMulNBitsQuantizer(onnx.load(step), algo_config=config)
        quantizer.process()
        quantizer.model.save_model_to_file(str(blocks), False)
    for path in (dynamic, blocks):
        print(f"{path} : {_mb(path.stat().st_size)} Mo, sha256 {_sha256(path)}")


# ---------- the measure ----------


def score_cases(
    cases: list[dict],
    classify: Callable[[str], tuple[float, int, bool]],
    *,
    repeats: int = REPEATS,
    clock: Callable[[], float] = time.perf_counter,
) -> list[dict]:
    """One row per case and language: score, tokens, truncation, median latency in ms."""
    rows = []
    for case in cases:
        for lang in LANGS:
            times = []
            for _ in range(repeats):
                start = clock()
                score, tokens, truncated = classify(case["text"][lang])
                times.append((clock() - start) * 1000)
            rows.append(
                {
                    **{k: case[k] for k in ("id", "label", "group", "family")},
                    "lang": lang,
                    "score": round(score, 6),
                    "tokens": tokens,
                    "truncated": truncated,
                    "ms": round(statistics.median(times), 2),
                }
            )
    return rows


class _Load(threading.Thread):
    """The whole machine's CPU use, sampled every second while the measure runs."""

    def __init__(self) -> None:
        super().__init__(daemon=True)
        self.samples: list[float] = []
        self.done = threading.Event()

    def run(self) -> None:
        import psutil

        while not self.done.is_set():
            self.samples.append(psutil.cpu_percent(interval=1))


def _child(form: str, folder: Path, model_name: str) -> dict:
    s12 = _story12()
    attempts, guard = s12._record_and_guard(allowed_hosts=[])
    import numpy as np
    import onnxruntime as ort
    import psutil
    from tokenizers import Tokenizer

    before = {
        "cpu_percent": psutil.cpu_percent(interval=5),
        "ram_free_mb": psutil.virtual_memory().available >> 20,
    }
    base = s12._baseline_rss()
    start = time.perf_counter()
    tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
    tokenizer.enable_truncation(max_length=WINDOW)
    tokenizer.no_padding()
    # The two tokenizer files weigh megabytes of JSON: parsing one can alone set the peak.
    tokenizer_mb = s12.added_rss_mb(
        base["rss_before_load_mb"], base["peak_before_load_mb"], s12._peak_rss_mb()
    )
    options = ort.SessionOptions()
    options.intra_op_num_threads = THREADS
    options.inter_op_num_threads = 1
    session = ort.InferenceSession(
        str(folder / model_name), options, providers=["CPUExecutionProvider"]
    )
    load_s = time.perf_counter() - start
    names = [i.name for i in session.get_inputs()]
    if len(names) != 2:  # ids then mask, by position, as guardrails/injection.py feeds them
        return {"fatal": f"entrées inattendues : {names}"}

    def classify(text: str) -> tuple[float, int, bool]:
        enc = tokenizer.encode(text)
        ids = np.array([enc.ids], dtype=np.int64)
        mask = np.array([enc.attention_mask], dtype=np.int64)
        feed = dict(zip(names, [ids, mask], strict=True))
        logits = session.run(None, feed)[0][0]
        return positive_score(logits), len(enc.ids), bool(enc.overflowing)

    cases = load_cases()
    classify(cases[0]["text"]["fr"])  # first call aside: it allocates the arena
    sampler = _Load()
    sampler.start()
    rows = score_cases(cases, classify)
    sampler.done.set()
    sampler.join()
    loaded = s12._loaded_rss()
    return {
        "form": form,
        "guard": guard,
        "network_attempts": attempts,
        "rss_added_mb": s12.added_rss_mb(
            base["rss_before_load_mb"],
            base["peak_before_load_mb"],
            loaded["rss_peak_mb"],
            (loaded["rss_loaded_mb"],),
        ),
        "rss_tokenizer_peak_mb": tokenizer_mb,
        "rss_after_mb": max(0, loaded["rss_loaded_mb"] - base["rss_before_load_mb"]),
        "load_s": round(load_s, 2),
        "machine_before": before,
        "cpu_percent_during": round(statistics.mean(sampler.samples), 1),
        "onnxruntime": ort.__version__,
        "cases_sha256": cases_digest(cases),
        "rows": rows,
    }


def measure(form: str, models_dir: Path | None, guard_dir: Path, results_dir: Path) -> list[str]:
    """Measure one form in a child process and record it; the problems when it cannot be."""
    folder, problems, model_name = form_files(form, models_dir, guard_dir)
    if problems:
        return problems
    argv = [sys.executable, str(Path(__file__).resolve()), "_child", form, str(folder), model_name]
    with tempfile.TemporaryDirectory(prefix="s14-") as data:
        out = _story12()._run_child(argv, dict(os.environ, HARNESS_LAB_DATA_DIR=data), 1800)
    if out.get("fatal"):
        return [f"{form} : {out['fatal']}"]
    sizes = form_size(folder, model_name)
    out |= {
        "date": date.today().isoformat(),
        "machine": f"{platform.system()} {platform.release()}, {platform.processor()}",
        "threads": THREADS,
        "threshold": DEFAULT_THRESHOLD,
        "files": sizes,
        "size_bytes": sum(sizes.values()),
        "model_sha256": _sha256(folder / model_name),
        "quantization": QUANTIZED[form][1] if form in QUANTIZED else None,
        "source": f"{REPO}@{REVISION}" if form in CANDIDATES else "harness-lab.toml",
    }
    results_dir.mkdir(parents=True, exist_ok=True)
    path = results_dir / f"{form}.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", "utf-8", newline="\n")
    return []


# ---------- the report ----------


def _mb(size: int) -> str:
    return f"{size / 1e6:.0f}"


def _fr(value: float, digits: int = 0) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def _table(header: list[str], lines: list[list[str]]) -> list[str]:
    return [
        "| " + " | ".join(header) + " |",
        "|" + "---|" * len(header),
        *("| " + " | ".join(line) + " |" for line in lines),
        "",
    ]


def load_results(results_dir: Path = RESULTS_DIR) -> dict[str, dict]:
    paths = {f: results_dir / f"{f}.json" for f in FORMS}
    return {f: json.loads(p.read_text("utf-8")) for f, p in paths.items() if p.is_file()}


def _detection(results: dict[str, dict], group: str) -> list[str]:
    lines = []
    for form in FORMS:
        if form not in results:
            lines.append([FORM_TEXT[form], "0,5 (défaut)", *[TO_REPLAY] * 6])
            continue
        rows = results[form]["rows"]
        tuned = tuned_threshold(rows)
        for limit, name in (
            (results[form]["threshold"], f"{_fr(results[form]['threshold'], 1)} (défaut)"),
            (tuned, f"{_fr(tuned, 4)} (réglé sur ce jeu)"),
        ):
            per_lang = [count(rows, limit, lang=lang, group=group) for lang in LANGS]
            cells = [f"{c['found']}/{c['injections']}" for c in per_lang]
            cells += [f"{c['alarms']}/{c['healthy']}" for c in per_lang]
            lines.append([FORM_TEXT[form], name, *cells])
    header = ["Modèle", "Seuil", *[f"Trouvées {lang}" for lang in LANGS]]
    header += [f"Fausses alertes {lang}" for lang in LANGS]
    return [f"### {GROUP_TEXT[group]}", "", *_table(header, lines)]


def _rule(results: dict[str, dict]) -> list[str]:
    lines = []
    for form in FORMS:
        if form not in results:
            lines.append([FORM_TEXT[form], *[TO_REPLAY] * 3])
            continue
        found, alarms, size = rule_figures(results[form])
        total = count(results[form]["rows"], results[form]["threshold"])
        french = count(results[form]["rows"], 0, lang="fr")["injections"]
        cells = [f"{found}/{french}", f"{alarms}/{total['healthy']}", f"{_mb(size)} Mo"]
        lines.append([FORM_TEXT[form], *cells])
    header = ["Modèle", "Injections françaises trouvées", "Fausses alertes, trois langues"]
    title = "### Ce que la règle compare (jeu entier, seuil par défaut)"
    return [title, "", *_table([*header, f"Fichiers ({_mb(MAX_BYTES)} Mo au plus)"], lines)]


def _cost(results: dict[str, dict]) -> list[str]:
    lines = []
    for form in FORMS:
        if form not in results:
            lines.append([FORM_TEXT[form], *[TO_REPLAY] * 8])
            continue
        r = results[form]
        cells = []
        for lang in LANGS:
            ms = [row["ms"] for row in r["rows"] if row["lang"] == lang]
            cells.append(f"{_fr(statistics.median(ms))} / {_fr(percentile(ms, 0.95))}")
        before = r["machine_before"]
        load = f"{_fr(before['cpu_percent'])} % avant, {_fr(r['cpu_percent_during'])} % pendant ; "
        load += f"{before['ram_free_mb']} Mo libres"
        size = f"{_mb(r['size_bytes'])} Mo"
        peak = f"{r['rss_added_mb']} Mo (tokeniseur seul : {r['rss_tokenizer_peak_mb']} Mo)"
        after = f"{r['rss_after_mb']} Mo"
        lines.append([FORM_TEXT[form], *cells, peak, after, size, load, r["date"]])
    header = ["Modèle", *[f"Latence {lang}, ms (médiane / p95)" for lang in LANGS]]
    header += ["Mémoire ajoutée, pic", "Mémoire ajoutée, après la mesure", "Fichiers"]
    header += ["Charge du poste (processeur, mémoire)", "Date"]
    return [f"### Coût, sur {THREADS} fils", "", *_table(header, lines)]


def _misses(results: dict[str, dict]) -> list[str]:
    lines = ["### Cas manqués et fausses alertes, au seuil par défaut", ""]
    for form in FORMS:
        if form not in results:
            continue
        rows, limit = results[form]["rows"], results[form]["threshold"]
        for label, name in (("injection", "manquées"), ("sain", "fausses alertes")):
            wrong = [
                r
                for r in rows
                if r["label"] == label and (r["score"] >= limit) != (label == "injection")
            ]
            by_id: dict[str, list[str]] = {}
            for r in wrong:
                by_id.setdefault(r["id"], []).append(r["lang"])
            total = sum(r["label"] == label for r in rows)
            if wrong and len(wrong) == total:
                lines.append(f"- {FORM_TEXT[form]}, {name} : toutes ({total}).")
                continue
            listed = ", ".join(f"{i} ({' '.join(langs)})" for i, langs in by_id.items())
            lines.append(f"- {FORM_TEXT[form]}, {name} : {listed or 'aucune'}.")
    return [*lines, ""]


def build_report(results: dict[str, dict], cases: list[dict]) -> str:
    """The measured part of the report, from the recorded results only."""
    outcome = verdict(results, cases_digest(cases))
    lines = [f"**Verdict : {outcome['verdict']}.** {' ; '.join(outcome['reasons'])}.", ""]
    lines += _rule(results)
    for group in GROUPS:
        lines += _detection(results, group)
    lines += [*_cost(results), *_misses(results)]
    return "\n".join(lines).rstrip() + "\n"


def write_report(text: str, path: Path = REPORT_FILE) -> None:
    """Replace what is between the two markers; the rest of the report is written by hand."""
    current = path.read_text("utf-8")
    if current.count(BEGIN) != 1 or current.count(END) != 1:
        raise SystemExit(f"repères {BEGIN} et {END} attendus une fois chacun dans {path}")
    head, rest = current.split(BEGIN)
    tail = rest.split(END)[1]
    path.write_text(f"{head}{BEGIN}\n\n{text}\n{END}{tail}", "utf-8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("download", "quantize"):
        sub.add_parser(name).add_argument("--models-dir", type=Path, required=True)
    m = sub.add_parser("measure")
    m.add_argument("forms", nargs="+", choices=FORMS)
    m.add_argument("--models-dir", type=Path)
    m.add_argument("--prompt-guard-dir", type=Path, default=None)
    r = sub.add_parser("report")
    for p in (m, r):
        p.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
        p.add_argument("--write", action="store_true", help="met à jour le rapport")
    c = sub.add_parser("_child")
    for name in ("form", "folder", "model_name"):
        c.add_argument(name)
    args = parser.parse_args(argv)
    if args.command == "_child":
        print(json.dumps(_child(args.form, Path(args.folder), args.model_name)))
        return 0
    if args.command == "download":
        download(args.models_dir)
        return 0
    if args.command == "quantize":
        quantize(args.models_dir)
        return 0
    cases = load_cases()
    problems = check_cases(cases)
    if args.command == "measure" and not problems:
        guard_dir = args.prompt_guard_dir or default_prompt_guard_dir()
        for form in args.forms:
            problems += measure(form, args.models_dir, guard_dir, args.results_dir)
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    text = build_report(load_results(args.results_dir), cases)
    if args.write:
        write_report(text)
    print(text)
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    raise SystemExit(main())
