"""Q10 bench: what building a structure with the default local model costs on the target PC.

Measures, for the four structures (LLM Wiki, PageIndex tree, GraphRAG graph, RAPTOR tree) and
three sizes of Exemplia text (about 2 000, 5 000 and 10 000 characters): the seconds per model
call, the input and output tokens, the process's peak RSS and the share of unreadable answers
(graph: `graph.parse_extraction`). It drives the workshop's own `RebuildRun` on a work copy of
the corpus, into a temporary folder: never `rag_lab_dir()`, never the user's data.

From the measures it draws the bound of a "live" construction during a demonstration
(`live_rebuild_max_chars`: the largest size whose slowest construction fits the objective,
two minutes by default) and the seconds per call of each target
(`[user_docs.local_rebuild_s_per_call]`), which Q9's `rebuild_estimate` reads (source `bench`).
It proposes the toml block in the report and never writes `harness-lab.toml`: Anaël agrees first.

    uv run python tools/bench/local_rebuild_bench.py run --model-path <GGUF> [--window 4096]
    uv run python tools/bench/local_rebuild_bench.py fake      # template, no model: not measured

`run` measures each structure in its own process (the script relaunches itself with
`--structures <one>`), so a structure's peak RSS is not the previous one's; the raw results of a
campaign go to their own folder under `tools/bench/results/`. The context window is the
`[context] window` of `harness-lab.toml` unless `--window` says otherwise (the one chosen in the
interface lives in the user's `settings.json`, which the bench never reads); the report gives it.

A run in error leaves the denominators of the rates (it is counted apart). The report says
"mesuré" only for what really ran. No network: the local engine only; no key is read. Only the
standard library is imported at module level (the workshop's modules load when a cell runs, once
`HARNESS_LAB_DATA_DIR` points to a temporary folder), so the tests reach the pure logic.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass, field, fields
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = "tools/bench/local_rebuild_bench.py"
REPORT = ROOT / "_bmad-output" / "implementation-artifacts" / "banc-structures-locales.md"
RESULTS_DIR = ROOT / "tools" / "bench" / "results"

STRUCTURES = ("wiki", "pageindex", "graph", "raptor")  # the targets of `RebuildRun`
LABELS = {
    "wiki": "LLM Wiki",
    "pageindex": "Arbre PageIndex",
    "graph": "Graphe (GraphRAG)",
    "raptor": "RAPTOR",
}
SIZES = (2000, 5000, 10000)
OBJECTIVE_S = 120.0  # two minutes at most, to be validated by Anaël
DEFAULT_MODEL_FILE = "Qwen3.5-2B-Q4_K_M.gguf"  # `config.DEFAULT_MODEL_FILE` (checked by a test)
N_CTX = 4096  # the window when none is given (the tests); `main` reads `[context] window`
TEMPLATE_MARK = "non mesuré, à rejouer par Anaël sur le PC cible"
LANG = "fr"


# --------------------------------------------------------------------------
# Pure logic: cells, bound, per-call durations.
# --------------------------------------------------------------------------


@dataclass
class Run:
    """One construction of one structure on one size."""

    structure: str
    size: int  # the characters really built (the nominal size is a ceiling)
    status: str  # "ok" or "error" (the run failed or a model call failed)
    seconds: float = 0.0  # the construction, wall clock
    calls: int = 0
    call_seconds: float = 0.0  # the model calls only
    input_tokens: int = 0
    output_tokens: int = 0
    unreadable: int = 0  # answers the structure cannot read
    readable_checked: int = 0  # answers it checked (graph: the extraction calls only)
    truncated: int = 0  # answers cut at the output reserve (finish_reason "length")
    peak_rss_mb: int | None = None
    error: str = ""

    @property
    def s_per_call(self) -> float | None:
        return self.call_seconds / self.calls if self.calls else None


def _mean(values: list[float]) -> float | None:
    return statistics.fmean(values) if values else None


@dataclass
class Cell:
    """The runs of one structure on one size: the errors leave every denominator."""

    structure: str
    size: int
    runs: list[Run] = field(default_factory=list)

    @property
    def ok(self) -> list[Run]:
        return [r for r in self.runs if r.status == "ok"]

    @property
    def errors(self) -> int:
        return len(self.runs) - len(self.ok)

    @property
    def seconds(self) -> float | None:
        return _mean([r.seconds for r in self.ok])

    @property
    def s_per_call(self) -> float | None:
        calls = sum(r.calls for r in self.ok)
        return sum(r.call_seconds for r in self.ok) / calls if calls else None

    @property
    def calls(self) -> float | None:
        return _mean([r.calls for r in self.ok])

    @property
    def input_tokens(self) -> float | None:
        return _mean([r.input_tokens for r in self.ok])

    @property
    def output_tokens(self) -> float | None:
        return _mean([r.output_tokens for r in self.ok])

    @property
    def peak_rss_mb(self) -> int | None:
        peaks = [r.peak_rss_mb for r in self.ok if r.peak_rss_mb is not None]
        return max(peaks) if peaks else None

    @property
    def unreadable_share(self) -> float | None:
        checked = sum(r.readable_checked for r in self.ok)
        return sum(r.unreadable for r in self.ok) / checked if checked else None

    @property
    def truncated_share(self) -> float | None:
        calls = sum(r.calls for r in self.ok)
        return sum(r.truncated for r in self.ok) / calls if calls else None


def group(runs: list[Run]) -> dict[tuple[str, int], Cell]:
    cells: dict[tuple[str, int], Cell] = {}
    for run in runs:
        cells.setdefault((run.structure, run.size), Cell(run.structure, run.size)).runs.append(run)
    return cells


@dataclass
class Verdict:
    max_chars: int | None  # None: no size fits, the live construction is unavailable
    slowest: dict[int, float]  # size -> its slowest structure's seconds (complete sizes only)
    incomplete: dict[int, list[str]]  # size -> the structures with no readable measure
    s_per_call: dict[str, float]  # structure -> seconds per call
    objective_s: float


def verdict(
    runs: list[Run],
    objective_s: float = OBJECTIVE_S,
    structures: tuple[str, ...] = STRUCTURES,
) -> Verdict:
    """`live_rebuild_max_chars` is the largest size whose slowest construction fits the
    objective; a size is judged only when every structure has a measure (an errored or missing
    one leaves it out, said in `incomplete`). The seconds per call of a structure: all its
    successful calls."""
    cells = group(runs)
    sizes = sorted({size for _, size in cells})
    slowest: dict[int, float] = {}
    incomplete: dict[int, list[str]] = {}
    for size in sizes:
        missing = [s for s in structures if (cells.get((s, size)) or Cell(s, size)).seconds is None]
        if missing:
            incomplete[size] = missing
            continue
        slowest[size] = max(cells[(s, size)].seconds or 0.0 for s in structures)
    fitting = [size for size, seconds in slowest.items() if seconds <= objective_s]
    per_call: dict[str, float] = {}
    for structure in structures:
        ok = [r for r in runs if r.structure == structure and r.status == "ok"]
        calls = sum(r.calls for r in ok)
        if calls:
            per_call[structure] = sum(r.call_seconds for r in ok) / calls
    return Verdict(max(fitting) if fitting else None, slowest, incomplete, per_call, objective_s)


def toml_block(v: Verdict) -> str:
    """The block to paste into `harness-lab.toml` once Anaël agrees (the script never writes it)."""
    lines = ["[user_docs]"]
    if v.max_chars is None and not v.slowest:
        lines.append("# live_rebuild_max_chars : pas de borne (aucune mesure complète)")
    elif v.max_chars is None:
        lines.append("# Aucune taille ne tient dans l'objectif : construction locale en direct")
        lines.append("# indisponible (0 : Q9 grise l'option en local, avec cette raison).")
        lines.append("live_rebuild_max_chars = 0")
    else:
        lines.append(f"live_rebuild_max_chars = {v.max_chars}")
    lines += ["", "[user_docs.local_rebuild_s_per_call]"]
    for structure in STRUCTURES:
        if structure in v.s_per_call:
            lines.append(f"{structure} = {v.s_per_call[structure]:.1f}")
        else:
            lines.append(f"# {structure} : non mesuré")
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Text of the sizes, drawn from Exemplia.
# --------------------------------------------------------------------------


def sample_text(texts: list[str], size: int) -> str:
    """The first paragraphs of the corpus, at most `size` characters, cut between paragraphs
    (a first paragraph longer than `size` is cut at `size`)."""
    paragraphs = [p.strip() for t in texts for p in t.split("\n\n") if p.strip()]
    out: list[str] = []
    total = 0
    for paragraph in paragraphs:
        add = len(paragraph) + (2 if out else 0)
        if total + add > size:
            break
        out.append(paragraph)
        total += add
    if not out and paragraphs:
        return paragraphs[0][:size]
    return "\n\n".join(out)


# --------------------------------------------------------------------------
# Metering generator: wraps any generator (the local model, or the fake one).
# --------------------------------------------------------------------------


class Meter:
    """Counts what goes through the generator of a run. `extraction_instruction`: the graph's
    extraction call is the one whose answers `graph.parse_extraction` must read."""

    def __init__(
        self,
        inner: Callable,
        clock: Callable[[], float],
        parse_extraction: Callable[[str], object | None],
        extraction_instruction: str | None,
        structure: str,
    ) -> None:
        self.inner = inner
        self.clock = clock
        self.parse = parse_extraction
        self.extraction_instruction = extraction_instruction
        self.structure = structure
        self.calls = 0
        self.call_seconds = 0.0
        self.input_tokens = 0
        self.output_tokens = 0
        self.unreadable = 0
        self.checked = 0
        self.failed = 0  # calls the engine failed (status error)
        self.truncated = 0  # answers cut at the output reserve (status limit)
        self.model_label = ""

    def __call__(self, ask):  # noqa: ANN001, ANN204
        began = self.clock()
        got = self.inner(ask)
        self.call_seconds += self.clock() - began
        self.calls += 1
        self.input_tokens += got.prompt_tokens
        self.output_tokens += got.output_tokens
        self.model_label = got.model_label or self.model_label
        if got.status not in ("completed", "limit"):
            self.failed += 1
            return got
        if got.status == "limit":
            self.truncated += 1
        if self.structure == "graph":
            if ask.instruction == self.extraction_instruction:
                self.checked += 1
                if self.parse(got.answer_text) is None:
                    self.unreadable += 1
        else:
            self.checked += 1
            if not got.answer_text.strip():
                self.unreadable += 1
        return got


def run_cell(
    structure: str,
    text: str,
    generator: Callable,
    *,
    clock: Callable[[], float] = time.monotonic,
    peak_rss: Callable[[], int | None] | None = None,
    work_dir: Path,
    window: int = N_CTX,
) -> tuple[Run, str]:
    """One `RebuildRun` of `structure` on `text`, in `work_dir` (a temporary folder). Returns
    the run and the model's label. The workshop's modules are loaded here, not at import."""
    from harness_lab import config
    from harness_lab.rag import graph as rag_graph
    from harness_lab.rag import lab as rag_lab
    from harness_lab.rag import workcopy
    from harness_lab.rag.corpus import load_rag_content

    content = load_rag_content(LANG)
    cfg = config.load_config()
    texts = rag_lab.load_lab_content(LANG)
    pipeline = rag_lab.default_pipeline(cfg)
    catalog = rag_lab.Catalog(texts, pipeline, {}, lang=LANG)
    copy = workcopy.WorkCopy(
        deleted=[d.id for d in content.documents],
        added={"banc_q10": workcopy.WorkDoc(title_text="Banc Q10", text=text)},
    )
    meter = Meter(
        generator,
        clock,
        rag_graph.parse_extraction,
        rag_lab._t("graph.extract_instruction", LANG),
        structure,
    )
    work_dir.mkdir(parents=True, exist_ok=True)
    deps = rag_lab.LabDeps(
        content=content,
        texts=texts,
        catalog=catalog,
        shipped_chunk_max_chars=cfg.rag_chunk_max_chars,
        brick_index=work_dir / "brick_index",
        brick_index_error=None,
        lab_dir=work_dir,  # the work copy's folder: never `config.rag_lab_dir()`
        embedder=None,  # type: ignore[arg-type]
        identity=None,  # type: ignore[arg-type]
        importer=None,  # type: ignore[arg-type]
        reranker=None,  # type: ignore[arg-type]
        cancelled=lambda: False,
        emit=lambda *_: None,
        rss=lambda: None,
        lang=LANG,
        generator=meter,
        work_copy=copy,
        window=window,
        reserve=config.OUTPUT_RESERVE,
    )
    began = clock()
    status = "error"
    error = ""
    try:
        status = rag_lab.RebuildRun("q10", "banc", pipeline, deps, target=structure).run()
    except Exception as exc:  # noqa: BLE001 - a crash is an errored run, counted apart
        error = f"{type(exc).__name__}: {exc}"
    seconds = clock() - began
    if status != "ok" and not error:
        error = f"RebuildRun a fini en « {status} »"
    if status == "ok" and meter.failed:
        status, error = "error", f"{meter.failed} appel(s) du moteur en erreur"
    if status == "ok" and not meter.calls:
        status, error = "error", "aucun appel du modèle"
    run = Run(
        structure=structure,
        size=len(text),
        status="ok" if status == "ok" else "error",
        seconds=seconds,
        calls=meter.calls,
        call_seconds=meter.call_seconds,
        input_tokens=meter.input_tokens,
        output_tokens=meter.output_tokens,
        unreadable=meter.unreadable,
        readable_checked=meter.checked,
        truncated=meter.truncated,
        peak_rss_mb=peak_rss() if peak_rss else None,
        error=error,
    )
    return run, meter.model_label


def exemplia_texts() -> list[str]:
    from harness_lab.rag import workcopy
    from harness_lab.rag.corpus import load_rag_content

    return [d.text for d in workcopy.documents(load_rag_content(LANG), LANG, None)]


# --------------------------------------------------------------------------
# Generators: the local model (llama-cpp-python) and the fake one.
# --------------------------------------------------------------------------


def peak_rss_mb() -> int | None:
    """The process's RSS high-water mark (it never goes down: one structure per process
    isolates it)."""
    try:
        import psutil

        info = psutil.Process().memory_info()
        if hasattr(info, "peak_wset"):  # Windows
            return info.peak_wset >> 20
    except ImportError:
        pass
    try:
        with open("/proc/self/status", encoding="ascii", errors="replace") as f:
            for line in f:
                if line.startswith("VmHWM:"):
                    return int(line.split()[1]) >> 10
    except (OSError, ValueError, IndexError):
        pass
    return None


class LocalGenerator:
    """The default local model, loaded once by llama-cpp-python, asked as the workshop asks a
    short task (`AppSession._rag_lab_generate`): the instruction as system prompt, the context
    and question as the user message, the model's own chat template rendered by the workshop's
    `render_template` with no reasoning (`enable_thinking` false when the template has it).
    Without a template in the GGUF, llama-cpp-python's chat completion."""

    def __init__(self, model_path: Path, window: int = N_CTX) -> None:
        from llama_cpp import Llama

        self.path = model_path
        self.window = window
        self.llm = Llama(model_path=str(model_path), n_ctx=window, verbose=False)
        self.label = model_path.name
        metadata = getattr(self.llm, "metadata", None) or {}
        self.template = str(metadata.get("tokenizer.chat_template") or "")

    def prompt(self, messages: list[dict]) -> str | None:
        """The prompt as the workshop renders it, or None without a template."""
        if not self.template:
            return None
        from harness_lab.context.render import render_template

        extra = {"enable_thinking": False} if "enable_thinking" in self.template else {}
        return render_template(self.template, messages, add_generation_prompt=True, **extra)

    def __call__(self, ask):  # noqa: ANN001, ANN204
        from harness_lab.rag.lab import Generated

        user = f"{ask.context_text}\n\n{ask.question}".strip()
        messages = [
            {"role": "system", "content": ask.instruction or ""},
            {"role": "user", "content": user},
        ]
        reserve = ask.reserve or 512
        began = time.monotonic()
        try:
            prompt = self.prompt(messages)
            if prompt is None:
                out = self.llm.create_chat_completion(
                    messages=messages, max_tokens=reserve, temperature=0.0
                )
            else:
                out = self.llm.create_completion(prompt=prompt, max_tokens=reserve, temperature=0.0)
        except Exception as exc:  # noqa: BLE001 - a failing call is a failed run, not a crash
            return Generated(
                self.label, user, 0, True, self.window, reserve, True, "error", error_text=str(exc)
            )
        choice = out["choices"][0]
        usage = out.get("usage", {})
        text = choice["text"] if prompt is not None else choice["message"].get("content")
        return Generated(
            model_label=self.label,
            prompt_text=prompt or user,
            prompt_tokens=int(usage.get("prompt_tokens", 0)),
            exact=True,
            window=self.window,
            reserve=reserve,
            system_prompt=True,
            status="limit" if choice.get("finish_reason") == "length" else "completed",
            answer_text=text or "",
            output_tokens=int(usage.get("completion_tokens", 0)),
            duration_ms=int((time.monotonic() - began) * 1000),
        )

    def version(self) -> str:
        import llama_cpp

        size = self.path.stat().st_size
        return f"{self.label} ({size / 1e9:.2f} Go), llama-cpp-python {llama_cpp.__version__}"


class FakeGenerator:
    """A deterministic stand-in for the template mode and the tests: every call lasts
    `seconds` of the shared fake clock, reads its prompt and writes a short answer. Every
    `unreadable_every`-th call writes an unreadable answer (nothing the structures can read)."""

    def __init__(
        self,
        clock: FakeClock,
        seconds: float = 1.0,
        unreadable_every: int = 0,
        fail_on: set[int] | None = None,
    ) -> None:
        self.clock = clock
        self.seconds = seconds
        self.unreadable_every = unreadable_every
        self.fail_on = fail_on or set()
        self.n = 0

    def __call__(self, ask):  # noqa: ANN001, ANN204
        from harness_lab.rag.lab import Generated

        self.n += 1
        self.clock.advance(self.seconds)
        prompt = f"{ask.instruction or ''}\n{ask.context_text}\n{ask.question}"
        base = {
            "model_label": "faux-generateur",
            "prompt_text": prompt,
            "prompt_tokens": len(prompt) // 4,
            "exact": False,
            "window": N_CTX,
            "reserve": ask.reserve or 512,
            "system_prompt": True,
        }
        if self.n in self.fail_on:
            return Generated(**base, status="error", error_text="panne simulée")
        if self.unreadable_every and self.n % self.unreadable_every == 0:
            answer = ""
        elif ask.instruction and "ENTITY" in ask.instruction:
            answer = "ENTITY: Exemplia | organisation\nRELATION: Exemplia | Télétravail | propose"
        else:
            answer = "Résumé court de la matière lue."
        return Generated(**base, answer_text=answer, output_tokens=len(answer) // 4)


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


# --------------------------------------------------------------------------
# Report, raw results (never overwritten).
# --------------------------------------------------------------------------


def _fmt(value: float | None, digits: int = 1, unit: str = "") -> str:
    return "—" if value is None else f"{value:.{digits}f}{unit}"


def _pct(value: float | None) -> str:
    return "—" if value is None else f"{value * 100:.0f} %"


def render_report(
    runs: list[Run],
    v: Verdict,
    *,
    measured: bool,
    when: datetime,
    model: str,
    sizes: tuple[int, ...],
    commands: list[str],
    json_name: str,
    window: int = N_CTX,
) -> str:
    cells = group(runs)
    if not measured:  # a template decides nothing: no bound, no value to paste
        v = Verdict(None, {}, {}, {}, v.objective_s)
    lines = ["# Banc : construire une structure avec le modèle local (Q10)", ""]
    if measured:
        lines.append(f"Statut : **mesuré** sur ce poste, le {when:%Y-%m-%d à %H:%M}.")
    else:
        lines.append(
            f"Statut : **{TEMPLATE_MARK}**. Les valeurs ci-dessous viennent du faux "
            "générateur du script : elles ne mesurent rien et ne servent à aucune décision."
        )
    lines += [
        "",
        "## À rejouer par Anaël",
        "",
        "Chaque commande tient sur une ligne, à lancer dans PowerShell à la racine du dépôt "
        "(aucun appel cloud ; le banc ne lit aucune clé).",
        "",
    ]
    lines += [f"- `{c}`" for c in commands]
    lines += [
        "",
        "## Contexte",
        "",
        f"- Date : {when:%Y-%m-%d %H:%M}",
        f"- Modèle : {model}",
        f"- Fenêtre de contexte : {window} tokens",
        f"- Objectif d'une construction en direct : {v.objective_s:.0f} s au plus (à valider "
        "par Anaël)",
        f"- Tailles (caractères tirés d'Exemplia, au plus) : {', '.join(str(s) for s in sizes)}",
        f"- Résultats bruts : `{json_name}`",
        "- Pic RSS : le plus haut atteint par le processus de la structure (chaque structure "
        "tourne dans son propre processus, qui charge le modèle puis construit les tailles dans "
        "l'ordre croissant) ; il ne redescend pas, donc la valeur d'une taille compte aussi le "
        "modèle et les tailles plus petites.",
        "",
        "## Structure × taille",
        "",
        "| Structure | Taille (car.) | Appels | s / appel | Construction (s) | Tokens entrée "
        "| Tokens sortie | Pic RSS du processus (Mo) | Illisibles | Coupées | "
        "Exécutions en erreur |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for structure in STRUCTURES:
        for size in sorted({s for _, s in cells}):
            cell = cells.get((structure, size))
            if cell is None:
                continue
            lines.append(
                f"| {LABELS[structure]} | {size} | {_fmt(cell.calls, 1)} "
                f"| {_fmt(cell.s_per_call, 2)} | {_fmt(cell.seconds, 1)} "
                f"| {_fmt(cell.input_tokens, 0)} | {_fmt(cell.output_tokens, 0)} "
                f"| {cell.peak_rss_mb if cell.peak_rss_mb is not None else '—'} "
                f"| {_pct(cell.unreadable_share)} | {_pct(cell.truncated_share)} "
                f"| {cell.errors} / {len(cell.runs)} |"
            )
    lines += [
        "",
        "Les moyennes et les parts d'illisibles ne comptent que les exécutions réussies : une "
        "exécution en erreur sort du dénominateur et figure dans la dernière colonne. Illisible "
        "= réponse que la structure ne sait pas lire (graphe : `graph.parse_extraction` renvoie "
        "rien, sur les appels d'extraction ; autres : réponse vide). Coupées = part des appels "
        "dont la réponse s'arrête à la réserve de sortie (la structure la lit quand même).",
        "",
        "## Borne d'une construction en direct",
        "",
    ]
    if v.slowest:
        lines += ["| Taille (car.) | Construction la plus lente (s) | Tient |", "|---|---|---|"]
        for size, seconds in sorted(v.slowest.items()):
            lines.append(
                f"| {size} | {seconds:.1f} | {'oui' if seconds <= v.objective_s else 'non'} |"
            )
        lines.append("")
    for size, missing in sorted(v.incomplete.items()):
        lines.append(
            f"- Taille {size} non jugée : aucune mesure réussie pour {', '.join(missing)}."
        )
    if not measured:
        lines.append(f"**Conclusion : aucune borne, {TEMPLATE_MARK}.**")
    elif v.max_chars is not None:
        lines.append(
            f"**Conclusion : `live_rebuild_max_chars` = {v.max_chars}** (la plus grande taille "
            f"dont la construction la plus lente tient dans {v.objective_s:.0f} s)."
        )
    elif v.slowest:
        lines.append(
            "**Conclusion : la construction locale « en direct » est indisponible** : aucune "
            f"taille ne tient dans {v.objective_s:.0f} s. Raison pour Q9 : l'option est grisée "
            "en local, avec « la construction par le modèle local est trop longue pour une "
            "démonstration »."
        )
    else:
        lines.append(
            "**Conclusion : pas de borne.** Aucune taille n'a de mesure complète (voir les "
            "exécutions en erreur) ; ce n'est pas la preuve qu'aucune taille ne tient."
        )
    lines += ["", "## Durée par appel et par cible (Q9, source `bench`)", ""]
    lines += ["| Cible | s / appel |", "|---|---|"]
    for structure in STRUCTURES:
        lines.append(f"| {structure} | {_fmt(v.s_per_call.get(structure), 2)} |")
    lines += [
        "",
        "## Valeurs pour `harness-lab.toml` (à coller après l'accord d'Anaël)",
        "",
        "Le script n'écrit pas `harness-lab.toml`.",
        "",
        "```toml",
        toml_block(v) if measured else "# " + TEMPLATE_MARK + " : aucune valeur à coller",
        "```",
        "",
    ]
    return "\n".join(lines)


def unique_path(path: Path) -> Path:
    """`path`, or the first `path-2`, `path-3`... that does not exist: nothing is overwritten."""
    if not path.exists():
        return path
    n = 2
    while True:
        candidate = path.with_name(f"{path.stem}-{n}{path.suffix}")
        if not candidate.exists():
            return candidate
        n += 1


def write_json(results_dir: Path, when: datetime, payload: dict) -> Path:
    results_dir.mkdir(parents=True, exist_ok=True)
    path = unique_path(results_dir / f"banc-structures-locales-{when:%Y%m%dT%H%M%S}.json")
    with path.open("x", encoding="utf-8") as f:  # "x": never replaces a file
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return path


def write_report(path: Path, text: str, *, measured: bool, when: datetime) -> Path:
    """Write the report. A report that already exists is kept: a measured one is renamed with
    its date before a new measured report takes its place; a measured report is never replaced
    by a template (that one goes beside it, `.gabarit.md`)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        old = path.read_text(encoding="utf-8")
        old_is_template = TEMPLATE_MARK in old
        if not measured and not old_is_template:
            path = unique_path(path.with_name(path.stem + ".gabarit.md"))
        elif measured and not old_is_template:
            stamp = datetime.fromtimestamp(path.stat().st_mtime)
            path.rename(unique_path(path.with_name(f"{path.stem}.{stamp:%Y%m%dT%H%M%S}.md")))
    path.write_text(text, encoding="utf-8")
    return path


def commands_for(objective_s: float, window: int) -> list[str]:
    """The commands to replay, one PowerShell line each: no cloud key, a new temporary data
    folder per launch (the bench creates it), the GGUF read from the user's models folder."""
    model = f'$env:LOCALAPPDATA + "\\HarnessLab\\models\\{DEFAULT_MODEL_FILE}"'
    prefix = (
        "Remove-Item Env:OPENROUTER_API_KEY -ErrorAction SilentlyContinue; "
        "$env:HARNESS_LAB_DATA_DIR = Join-Path $env:TEMP "
        '("hl-q10-" + (Get-Date -Format yyyyMMddHHmmss)); '
    )
    return [
        prefix + f"uv run python {SCRIPT} run --model-path ({model}) --window {window} "
        f"--objective-s {objective_s:g}",
        prefix + f"uv run python {SCRIPT} fake",
    ]


# --------------------------------------------------------------------------
# Command line.
# --------------------------------------------------------------------------


def _user_data_dirs() -> list[Path]:
    """The user's real data folders (`config.data_dir()` without the override, and the former
    one it migrates from), computed without importing the workshop."""
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local"))
        return [base / "HarnessLab", base / "WaveStack"]
    share = Path.home() / ".local" / "share"
    return [share / "harness-lab", share / "wavestack"]


def _ensure_temp_data_dir() -> Path:
    """The workshop's modules read and write the data folder: without `HARNESS_LAB_DATA_DIR`
    the bench makes its own fresh temporary one; a given one is created if missing, and the
    user's real data folder (or a folder inside it) is refused (`ValueError`)."""
    current = os.environ.get("HARNESS_LAB_DATA_DIR")
    if not current:
        folder = Path(tempfile.mkdtemp(prefix="hl-q10-"))
        os.environ["HARNESS_LAB_DATA_DIR"] = str(folder)
        return folder
    folder = Path(current).resolve()
    for real in _user_data_dirs():
        real = real.resolve()
        if folder == real or real in folder.parents:
            raise ValueError(
                f"HARNESS_LAB_DATA_DIR désigne le dossier de données réel ({real}) : le banc "
                "exige un dossier temporaire."
            )
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _config_window() -> int:
    """`[context] window` of `harness-lab.toml` (the data folder is a temporary one: the window
    chosen in the interface, kept in the user's `settings.json`, is not read)."""
    from harness_lab import config

    return config.load_config().context_window


def _record(run: Run) -> dict:
    return run.__dict__ | {"s_per_call": run.s_per_call}


def _run_from(record: dict) -> Run:
    names = {f.name for f in fields(Run)}
    return Run(**{k: v for k, v in record.items() if k in names})


def execute(
    generator: Callable,
    clock: Callable[[], float],
    *,
    structures: tuple[str, ...],
    sizes: tuple[int, ...],
    repeats: int,
    work_root: Path,
    peak: Callable[[], int | None] | None,
    log: Callable[[str], None] = lambda _: None,
    window: int = N_CTX,
    on_run: Callable[[list[Run]], None] | None = None,
) -> tuple[list[Run], str]:
    texts = exemplia_texts()
    runs: list[Run] = []
    label = ""
    for structure in structures:
        for size in sizes:
            text = sample_text(texts, size)
            for n in range(repeats):
                folder = work_root / f"{structure}-{size}-{n}"
                run, model = run_cell(
                    structure,
                    text,
                    generator,
                    clock=clock,
                    peak_rss=peak,
                    work_dir=folder,
                    window=window,
                )
                label = model or label
                runs.append(run)
                if on_run is not None:
                    on_run(runs)
                log(f"{structure} {run.size} car. : {run.status} en {run.seconds:.1f} s")
    return runs, label


def _child(
    model_path: Path,
    structures: tuple[str, ...],
    sizes: tuple[int, ...],
    repeats: int,
    window: int,
    work_root: Path,
    out: Path,
) -> int:
    """One structure in this process: its runs go to `out`, rewritten after each run, so a
    crash on a large size keeps the smaller ones."""
    generator = LocalGenerator(model_path, window)
    model = generator.version()

    def save(runs: list[Run]) -> None:
        out.parent.mkdir(parents=True, exist_ok=True)
        part = out.with_name(out.name + ".part")
        payload = {"model": model, "window": window, "runs": [_record(r) for r in runs]}
        part.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(part, out)

    save([])
    execute(
        generator,
        time.monotonic,
        structures=structures,
        sizes=sizes,
        repeats=repeats,
        work_root=work_root,
        peak=peak_rss_mb,
        log=lambda m: print(m, flush=True),
        window=window,
        on_run=save,
    )
    return 0


def measure_per_process(
    model_path: Path,
    structures: tuple[str, ...],
    sizes: tuple[int, ...],
    *,
    repeats: int,
    window: int,
    results_dir: Path,
    when: datetime,
    runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
    log: Callable[[str], None] = lambda _: None,
) -> tuple[list[Run], str]:
    """Each structure in its own process (this script, `--json-out`), so its peak RSS is its
    own. A run the process did not write (crash, out of memory) is an errored run."""
    texts = exemplia_texts()
    real = {size: len(sample_text(texts, size)) for size in sizes}
    results_dir.mkdir(parents=True, exist_ok=True)
    runs: list[Run] = []
    model = ""
    for structure in structures:
        name = f"banc-structures-locales-{when:%Y%m%dT%H%M%S}-{structure}.json"
        out = unique_path(results_dir / name)
        command = [
            sys.executable,
            str(Path(__file__).resolve()),
            "run",
            "--model-path",
            str(model_path),
            "--structures",
            structure,
            "--sizes",
            *[str(s) for s in sizes],
            "--repeats",
            str(repeats),
            "--window",
            str(window),
            "--json-out",
            str(out),
        ]
        log(f"{structure} : processus à part")
        code = runner(command, check=False).returncode
        got: list[Run] = []
        if out.is_file():
            payload = json.loads(out.read_text(encoding="utf-8"))
            got = [_run_from(r) for r in payload.get("runs", [])]
            model = payload.get("model") or model
        runs += got
        for size in sizes:
            missing = repeats - sum(1 for r in got if r.size == real[size])
            runs += [
                Run(
                    structure,
                    real[size],
                    "error",
                    error=f"le processus de la structure s'est arrêté (code {code})",
                )
                for _ in range(max(missing, 0))
            ]
    return runs, model


def _shown(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "mode", choices=("run", "fake"), help="run: the local model; fake: template"
    )
    parser.add_argument("--model-path", type=Path, help="the default model's GGUF (run)")
    parser.add_argument("--structures", nargs="+", choices=STRUCTURES, default=list(STRUCTURES))
    parser.add_argument("--sizes", nargs="+", type=int, default=list(SIZES))
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--objective-s", type=float, default=OBJECTIVE_S)
    parser.add_argument(
        "--window", type=int, help="context window in tokens (default: [context] window)"
    )
    parser.add_argument("--report", type=Path, default=REPORT)
    parser.add_argument(
        "--results-dir", type=Path, help="the campaign's folder (default: a new one in results/)"
    )
    parser.add_argument("--json-out", type=Path, help=argparse.SUPPRESS)  # one structure's process
    args = parser.parse_args(argv)

    os.environ.pop("OPENROUTER_API_KEY", None)  # never used: no cloud call
    try:
        data = _ensure_temp_data_dir()
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    structures, sizes = tuple(args.structures), tuple(sorted(set(args.sizes)))
    window = args.window or _config_window()
    if window <= 512:  # `config.OUTPUT_RESERVE`: no room left for the context
        print("--window doit dépasser la réserve de sortie (512 tokens).", file=sys.stderr)
        return 2
    when = datetime.now()
    work_root = Path(tempfile.mkdtemp(prefix="hl-q10-work-", dir=data))
    if args.mode == "run":
        if args.model_path is None or not args.model_path.is_file():
            print(
                "run exige --model-path vers le GGUF du modèle local par défaut.", file=sys.stderr
            )
            return 2
        if args.json_out is not None:
            return _child(
                args.model_path, structures, sizes, args.repeats, window, work_root, args.json_out
            )
        results_dir = args.results_dir or unique_path(
            RESULTS_DIR / f"{when:%Y-%m-%d}-q10-structures-locales"
        )
        runs, model = measure_per_process(
            args.model_path,
            structures,
            sizes,
            repeats=args.repeats,
            window=window,
            results_dir=results_dir,
            when=when,
            log=lambda m: print(m, flush=True),
        )
        model = model or f"{args.model_path.name} (aucune mesure réussie)"
        measured = True
    else:
        results_dir = args.results_dir or unique_path(RESULTS_DIR / f"{when:%Y-%m-%d}-q10-gabarit")
        clock = FakeClock()
        runs, _ = execute(
            FakeGenerator(clock, seconds=1.0),
            clock,
            structures=structures,
            sizes=sizes,
            repeats=args.repeats,
            work_root=work_root,
            peak=None,
            window=window,
        )
        model, measured = "faux générateur (aucun modèle)", False
    v = verdict(runs, args.objective_s, structures)
    json_path = write_json(
        results_dir,
        when,
        {
            "measured": measured,
            "model": model,
            "window": window,
            "date": when.isoformat(timespec="seconds"),
            "objective_s": args.objective_s,
            "runs": [_record(r) for r in runs],
            # a template decides nothing: no bound under the contract's name
            "live_rebuild_max_chars": v.max_chars if measured else None,
            "s_per_call": v.s_per_call if measured else None,
        },
    )
    text = render_report(
        runs,
        v,
        measured=measured,
        when=when,
        model=model,
        sizes=sizes,
        commands=commands_for(args.objective_s, window),
        json_name=_shown(json_path),
        window=window,
    )
    report = write_report(args.report, text, measured=measured, when=when)
    print(f"Rapport : {report}\nRésultats bruts : {json_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
