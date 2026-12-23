"""L0 bench: routing by task (light or strong model), outside the product.

Measures each decision tier on twenty labelled French prompts
(`tools/bench/data/v2l0_prompts.yaml`): written rule (no model), local classifier
(deberta_xsmall), cloud decision API, local judge (default SLM, constrained output) and cloud
judge. Commands (PowerShell, from the repository root, one line each):

    uv run python tools/bench/v2l0_routing_bench.py rule
    uv run <W> python tools/bench/v2l0_routing_bench.py local deberta_xsmall --download
    uv run python tools/bench/v2l0_routing_bench.py local slm_judge

The local tiers measure next to the default SLM (RAM criterion): its GGUF is `--slm`, or the
only generative GGUF of HarnessLab's models folder. `--download` fetches the classifier once
(Hugging Face hosts only, under the guard); the measuring child runs offline, without proxy
and without any `*_API_KEY` variable.
    uv run python tools/bench/v2l0_routing_bench.py cloud api --spend
    uv run python tools/bench/v2l0_routing_bench.py cloud judge_cloud --spend
    uv run python tools/bench/v2l0_routing_bench.py report

where <W> is `--with onnxruntime --with tokenizers --with huggingface-hub` (`replay_command`).

Rules of the bench: every command writes its own timestamped file in the result folder (a
previous survey is never overwritten); an erroring decision leaves the agreement denominator
and is counted apart; the report regenerates from whatever files exist; a tier is "measured"
only if it really ran. The cloud tiers read the key from the environment variable only (never
a file): without it they are "non mesuré : pas de clé" and no network call is attempted. The
spending ceiling is cumulative across invocations (JSONL ledger, read at each start).
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import platform
import statistics
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROMPTS_FILE = Path(__file__).resolve().parent / "data" / "v2l0_prompts.yaml"
RESULTS_DIR = Path(__file__).resolve().parent / "results"
LEDGER = RESULTS_DIR / "v2l0-depenses.jsonl"
DEFAULT_RESULT_DIR = RESULTS_DIR / "2026-12-20-v2l0"

LABELS = ("leger", "fort")
CEILING_USD = 2.0  # decision 20 of 2026-12-20, cumulative
LATENCY_MEDIAN_MAX_MS = 1000  # decision-model-candidates.md: routing inside the turn
LATENCY_MAX_MS = 3000  # same document, criterion 3: maximum of one decision
RAM_BUDGET_MB = 4096  # same document, criterion 2 (NFR-2): peak RSS, default SLM loaded
DEFAULT_THRESHOLD = 0.5  # proposed [routing] threshold, not calibrated by this bench
AGREEMENT_RETAINED = 0.8
FREE_RAM_MIN_MB = 4096
KEY_ENV = "OPENROUTER_API_KEY"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

# `license`: True when compatible with a hand-over to clients (criterion 6), None while it is
# still to be read (caps the verdict at "à surveiller"). `pinned`: the measure must record the
# model commit (criterion 5).
TIERS = {
    "rule": {
        "label": "règle écrite (sans modèle)",
        "judge": False,
        "cloud": False,
        "license": True,
        "pinned": False,
    },
    "deberta_xsmall": {
        "label": "classifieur local deberta_xsmall",
        "judge": False,
        "cloud": False,
        "license": True,  # MIT (decision-model-candidates.md)
        "pinned": True,
    },
    "api": {
        "label": "API de décision cloud (OpenRouter)",
        "judge": False,
        "cloud": True,
        "license": None,  # provider terms, to read
        "pinned": False,
    },
    "slm_judge": {
        "label": "juge local (SLM actif)",
        "judge": True,
        "cloud": False,
        "license": True,  # the V1 default SLM's, already retained
        "pinned": False,
    },
    "judge_cloud": {
        "label": "juge cloud (Claude Haiku 5.5)",
        "judge": True,
        "cloud": True,
        "license": None,
        "pinned": False,
    },
}
# Model ids and prices are NOT verified (no network tonight): "à vérifier" in the report.
CLOUD_DEFAULTS = {
    "api": {"model": "openai/gpt-5-nano", "usd_per_mtok_in": 0.05, "usd_per_mtok_out": 0.40},
    "judge_cloud": {
        "model": "anthropic/claude-haiku-5.5",
        "usd_per_mtok_in": 1.0,
        "usd_per_mtok_out": 5.0,
    },
}

CRITERIA = {
    "leger": "Une réponse courte suffit : un fait, une définition, un calcul simple ou une "
    "reformulation.",
    "fort": "La demande exige un raisonnement en plusieurs étapes, une analyse, une comparaison "
    "ou un texte long structuré.",
}

# -- written rule ----------------------------------------------------------------------------
# Written by the agent while reading these very 20 prompts: its agreement on them is optimistic
# (no held-out set), to confirm on new prompts before trusting it as a default.
RULE_TUNED_ON_SET = True
RULE_LENGTH_CHARS = 170
RULE_KEYWORDS = (
    "compare", "analyse", "audit", "plan ", "étapes", "stratégie", "synthèse", "rédige",
    "démontre", "explique pas à pas", "justifie", "recommande", "chronologie", "scénario",
    "pourquoi", "reconstitue", "regroupe",
)  # fmt: skip


def rule_label(text: str) -> str:
    """The written rule: a reasoning keyword, or a long request, goes to the strong model."""
    low = text.lower()
    if any(k in low for k in RULE_KEYWORDS) or len(text) > RULE_LENGTH_CHARS:
        return "fort"
    return "leger"


# -- data ------------------------------------------------------------------------------------


def load_prompts(path: Path = PROMPTS_FILE) -> list[dict]:
    import yaml

    data = yaml.safe_load(path.read_text("utf-8"))["prompts"]
    problems = prompt_problems(data)
    if problems:
        raise ValueError("; ".join(problems))
    return data


def prompt_problems(prompts: list[dict]) -> list[str]:
    problems = []
    if len(prompts) != 20:
        problems.append(f"20 prompts attendus, {len(prompts)} trouvés")
    ids = [p.get("id") for p in prompts]
    if len(set(ids)) != len(ids):
        problems.append("identifiants en double")
    for p in prompts:
        if p.get("label") not in LABELS:
            problems.append(f"{p.get('id')} : étiquette inconnue {p.get('label')!r}")
        if not str(p.get("why") or "").strip():
            problems.append(f"{p.get('id')} : justification manquante")
    counts = {lab: sum(1 for p in prompts if p.get("label") == lab) for lab in LABELS}
    if min(counts.values()) < 5:
        problems.append(f"classes trop déséquilibrées : {counts}")
    return problems


def base_rate(prompts: list[dict]) -> float:
    """Share of the majority label: what a constant answer would score."""
    return max(sum(1 for p in prompts if p["label"] == lab) for lab in LABELS) / len(prompts)


# -- verdicts (pure, tested on built JSON) ---------------------------------------------------


def is_error(row: dict) -> bool:
    return row.get("label") not in LABELS


def summarize(rows: list[dict]) -> dict:
    """Agreement over the non-erroring rows only; errors are counted apart."""
    ok = [r for r in rows if not is_error(r)]
    times = [r["ms"] for r in ok if isinstance(r.get("ms"), int | float)]
    hits = sum(1 for r in ok if r["label"] == r["expected"])
    costs = [r["cost_usd"] for r in ok if isinstance(r.get("cost_usd"), int | float)]
    return {
        "decisions": len(rows),
        "errors": len(rows) - len(ok),
        "scored": len(ok),
        "hits": hits,
        "agreement": round(hits / len(ok), 3) if ok else None,
        "latency_median_ms": round(statistics.median(times), 1) if times else None,
        "latency_max_ms": max(times) if times else None,
        "cost_per_decision_usd": round(sum(costs) / len(costs), 6) if costs else None,
    }


def verdict(tier: str, result: dict, base: float = 0.5) -> dict:
    """Verdict of a tier from its result JSON: retenu, écarté, à surveiller, référence (judge
    without a threshold), or non mesuré (with the reason)."""
    info = TIERS[tier]
    status = result.get("status")
    if status != "measured":
        return {"verdict": "non mesuré", "reason": result.get("reason") or str(status)}
    s = summarize(result.get("rows") or [])
    if s["scored"] == 0:
        return {"verdict": "non mesuré", "reason": "aucune décision sans erreur", "summary": s}
    agreement, median, top = s["agreement"], s["latency_median_ms"], s["latency_max_ms"]
    suffix = "" if result.get("target_pc") else " (poste de dev, à remesurer)"
    caveat = ""
    if tier == "rule" and RULE_TUNED_ON_SET:
        caveat = " ; règle écrite sur ces mêmes 20 prompts : accord optimiste, à confirmer"

    def out(label: str, reason: str) -> dict:
        return {"verdict": label + suffix, "reason": reason + caveat, "summary": s}

    # Blocking criteria of decision-model-candidates.md for the local tiers: RAM, offline.
    peak = result.get("rss_peak_mb")
    if not info["cloud"] and isinstance(peak, int | float) and peak > RAM_BUDGET_MB:
        return out("écarté", f"RAM : pic {peak} Mo > {RAM_BUDGET_MB} Mo (SLM chargé)")
    if not info["cloud"] and result.get("network_hosts"):
        return out("écarté", f"hors ligne : tentative réseau vers {result['network_hosts'][:3]}")
    if info["license"] is False:
        return out("écarté", "licence incompatible avec une remise à des clients")
    if agreement <= base:
        return out("écarté", f"accord {agreement:.0%} au plus égal au taux de base {base:.0%}")
    if info["judge"]:  # no latency threshold: a reference, judged on agreement only
        label = "référence" if agreement >= AGREEMENT_RETAINED else "à surveiller"
        return out(label, "juge sans seuil de latence")
    if median is not None and median > LATENCY_MEDIAN_MAX_MS:
        return out("écarté", f"latence médiane {median} ms > {LATENCY_MEDIAN_MAX_MS} ms")
    if top is not None and top > LATENCY_MAX_MS:
        return out("écarté", f"latence maximale {top} ms > {LATENCY_MAX_MS} ms")
    if agreement < AGREEMENT_RETAINED:
        return out("à surveiller", f"accord {agreement:.0%} sous {AGREEMENT_RETAINED:.0%}")
    if info["license"] is None:
        return out("à surveiller", "conditions du fournisseur à relire (licence, données)")
    if info["pinned"] and not result.get("revisions"):
        return out("à surveiller", "commit du modèle non consigné par la mesure")
    return out("retenu", "accord et latence suffisants")


def recommend(verdicts: dict[str, dict]) -> dict:
    """Proposed [routing] defaults (Anaël decides): the retained tier of best agreement
    (ties: the cheapest, in TIERS order); cascade when another measured tier agrees more."""
    retained = [
        (t, v["summary"]["agreement"])
        for t, v in verdicts.items()
        if v["verdict"].startswith("retenu")
    ]
    if not retained:
        return {
            "tier": "rule",
            "threshold": DEFAULT_THRESHOLD,
            "cascade": False,
            "basis": "aucun échelon retenu sur des mesures : défaut provisoire (règle écrite)",
        }
    order = list(TIERS)
    best = max(retained, key=lambda r: (r[1], -order.index(r[0])))
    stronger = [
        t
        for t, v in verdicts.items()
        if t != best[0]
        and v.get("summary")
        and v["summary"]["agreement"] is not None
        and v["summary"]["agreement"] > best[1]
        and v["verdict"].split(" (")[0] in ("retenu", "référence")
    ]
    return {
        "tier": best[0],
        "threshold": DEFAULT_THRESHOLD,
        "cascade": bool(stronger),
        "basis": f"accord {best[1]:.0%} ; seuil {DEFAULT_THRESHOLD} non calibré "
        "(à ajuster sur le PC cible)"
        + (f" ; escalade possible vers {', '.join(stronger)}" if stronger else "")
        + (
            " ; règle écrite sur ces mêmes prompts : accord optimiste, à confirmer sur des "
            "prompts neufs"
            if best[0] == "rule" and RULE_TUNED_ON_SET
            else ""
        ),
    }


# -- spending ledger (cumulative across invocations) -----------------------------------------


def ledger_read(path: Path = LEDGER) -> tuple[float, int, int]:
    """(total spent, calls journalled, unreadable lines). An unreadable line is an unknown
    spend: the cloud run refuses to go on while there is one."""
    if not path.is_file():
        return 0.0, 0, 0
    total, calls, bad = 0.0, 0, 0
    for line in path.read_text("utf-8").splitlines():
        if not line.strip():
            continue
        try:
            total += float(json.loads(line).get("cost_usd") or 0)
            calls += 1
        except (ValueError, TypeError, AttributeError):
            bad += 1
    return round(total, 8), calls, bad


def ledger_total(path: Path = LEDGER) -> float:
    return ledger_read(path)[0]


def ledger_append(entry: dict, path: Path = LEDGER) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def call_cost(usage: dict, price: dict) -> float:
    """The cost the provider reports (`usage.cost`, OpenRouter), else the configured prices."""
    reported = usage.get("cost")
    if isinstance(reported, int | float) and not isinstance(reported, bool):
        return round(float(reported), 8)
    return round(
        (usage.get("prompt_tokens") or 0) * price["usd_per_mtok_in"] / 1e6
        + (usage.get("completion_tokens") or 0) * price["usd_per_mtok_out"] / 1e6,
        8,
    )


def parse_label(content: str) -> str:
    low = (content or "").strip().lower().replace("é", "e")
    for lab in LABELS:
        if low.startswith(lab):
            return lab
    return "erreur : réponse inattendue"


def cloud_messages(text: str) -> list[dict]:
    rules = "\n".join(f"- {k} : {v}" for k, v in CRITERIA.items())
    return [
        {
            "role": "system",
            "content": "Tu es un routeur. Classe la demande selon les critères ci-dessous. "
            f"Réponds par l'étiquette seule (leger ou fort).\n{rules}",
        },
        {"role": "user", "content": text},
    ]


def run_cloud(
    tier: str,
    prompts: list[dict],
    post,
    ledger: Path = LEDGER,
    ceiling: float = CEILING_USD,
    clock=time.perf_counter,
    model: str | None = None,
) -> dict:
    """Runs a cloud tier. `post(model, messages)` returns `{content, usage}` (injected: the
    network is only behind it). Each call is journalled with its cost; the run stops at the
    cumulative ceiling and keeps the rows already paid for."""
    price = dict(CLOUD_DEFAULTS[tier])
    if model:
        price["model"] = model
    rows, stopped = [], None
    for p in prompts:
        spent, _, bad = ledger_read(ledger)
        if bad:
            stopped = f"journal des dépenses illisible ({bad} ligne(s)) : dépense inconnue, arrêt"
            break
        if spent >= ceiling:
            stopped = f"plafond de {ceiling} $ atteint ({spent} $ déjà dépensés, journal cumulé)"
            break
        t0 = clock()
        try:
            out = post(price["model"], cloud_messages(p["text"]))
        except Exception as exc:  # noqa: BLE001 - recorded as an error row
            rows.append(
                {"prompt": p["id"], "expected": p["label"], "label": f"erreur : {exc!r}"[:200]}
            )
            continue
        ms = round((clock() - t0) * 1000, 1)
        cost = call_cost(out.get("usage") or {}, price)
        ledger_append(
            {
                "at": datetime.now(UTC).isoformat(timespec="seconds"),
                "tier": tier,
                "model": price["model"],
                "prompt": p["id"],
                "usage": out.get("usage"),
                "cost_usd": cost,
            },
            ledger,
        )
        rows.append(
            {
                "prompt": p["id"],
                "expected": p["label"],
                "label": parse_label(out.get("content", "")),
                "ms": ms,
                "cost_usd": cost,
            }
        )
    return {
        "tier": tier,
        "status": "measured" if rows else "non mesuré",
        "reason": stopped,
        "stopped_at_ceiling": stopped,
        "model": price["model"],
        "prices_usd_per_mtok": [price["usd_per_mtok_in"], price["usd_per_mtok_out"]],
        "prices_verified": False,
        "rows": rows,
        "spent_total_usd": ledger_total(ledger),
    }


def openrouter_post(key: str):
    """The real call, built only when a key is present (never during the tests)."""
    import httpx

    def post(model: str, messages: list[dict]) -> dict:
        r = httpx.post(
            OPENROUTER_URL,
            headers={"Authorization": f"Bearer {key}"},
            json={"model": model, "messages": messages, "max_tokens": 256, "temperature": 0},
            timeout=60,
        )
        r.raise_for_status()
        data = r.json()
        return {"content": data["choices"][0]["message"]["content"], "usage": data.get("usage")}

    return post


# -- measuring -------------------------------------------------------------------------------


def _repo_commit() -> str | None:
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return (proc.stdout.strip() or None) if proc.returncode == 0 else None


def _package_versions() -> dict:
    from importlib.metadata import PackageNotFoundError, version

    out = {}
    for name in ("httpx", "pyyaml", "psutil", "llama-cpp-python"):
        try:
            out[name] = version(name)
        except PackageNotFoundError:
            out[name] = None
    return out


def machine_info() -> dict:
    """Where and with what the survey ran: machine, repository commit, bench and prompts
    fingerprints, package versions (criterion 5 of decision-model-candidates.md)."""
    return {
        "platform": platform.platform(),
        "python": platform.python_version(),
        "target_pc": False,
        "note": "poste de dev, à remesurer sur le PC cible",
        "at": datetime.now(UTC).isoformat(timespec="seconds"),
        "repo_commit": _repo_commit(),
        "bench_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "prompts_sha256": hashlib.sha256(PROMPTS_FILE.read_bytes()).hexdigest(),
        "package_versions": _package_versions(),
    }


def measure_rule(prompts: list[dict], clock=time.perf_counter) -> dict:
    rows = []
    for p in prompts:
        t0 = clock()
        label = rule_label(p["text"])
        rows.append(
            {
                "prompt": p["id"],
                "expected": p["label"],
                "label": label,
                "ms": round((clock() - t0) * 1000, 3),
            }
        )
    return {
        "tier": "rule",
        "status": "measured",
        "rows": rows,
        "ram_added_mb": 0,
        "rule": {"length_chars": RULE_LENGTH_CHARS, "keywords": list(RULE_KEYWORDS)},
        **machine_info(),
    }


def free_ram_mb() -> int | None:
    try:
        import psutil

        return psutil.virtual_memory().available >> 20
    except Exception:  # noqa: BLE001
        return None


def local_preconditions(tier: str, models_dir: Path, free_mb: int | None) -> str | None:
    """Why a local tier is not run here (None: it can be), without loading anything."""
    if free_mb is None or free_mb < FREE_RAM_MIN_MB:
        return f"RAM libre {free_mb} Mo sous {FREE_RAM_MIN_MB} Mo"
    if tier == "deberta_xsmall" and not deberta_present(models_dir):
        return MODEL_ABSENT
    return None


MODEL_ABSENT = "modèle absent du disque"
DEBERTA_REPO = "MoritzLaurer/deberta-v3-xsmall-zeroshot-v1.1-all-33"
DEBERTA_FILES = ("config.json", "tokenizer.json", "onnx/model_quantized.onnx")


def deberta_present(models_dir: Path) -> bool:
    """A snapshot holds every file the measure needs (a partial download is absent)."""
    snaps = models_dir / "hf" / f"models--{DEBERTA_REPO.replace('/', '--')}" / "snapshots"
    return snaps.is_dir() and any(
        s.is_dir() and all((s / f).is_file() for f in DEBERTA_FILES) for s in snaps.iterdir()
    )


def child_env(base: dict[str, str], models_dir: Path) -> dict[str, str]:
    """The measuring child's environment: no proxy, Hugging Face offline, and no API key at
    all (the child never needs one; a key left in the session must not reach it)."""
    env = {k: v for k, v in base.items() if k != KEY_ENV and not k.upper().endswith("_API_KEY")}
    for name in [n for n in env if n.lower() in ("http_proxy", "https_proxy", "all_proxy")]:
        del env[name]
    env["HF_HUB_OFFLINE"] = "1"
    env["HF_HUB_DISABLE_TELEMETRY"] = "1"
    env["HF_MODULES_CACHE"] = str(models_dir / "hf_modules")
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def _run_child(argv: list[str], env: dict[str, str]) -> tuple[int, str, str]:
    proc = subprocess.run(
        argv,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=1800,
        check=False,
    )
    return proc.returncode, proc.stdout, proc.stderr


def _download(tier: str, models_dir: Path) -> dict:
    """The v2s6 download (Hugging Face hosts only, under the guard), in this process."""
    b = _load_v2s6()
    models_dir.mkdir(parents=True, exist_ok=True)
    return b.download_candidate(b.candidate(tier), models_dir)


def _resolve_slm(arg: str | None) -> tuple[Path | None, str | None]:
    """`--slm`, or the only generative GGUF of HarnessLab's models folder (as v2s6)."""
    b = _load_v2s6()
    return b.resolve_slm(arg, b._slm_search_dir())


def replay_command(tier: str) -> str:
    if tier == "deberta_xsmall":
        return (
            "uv run --with onnxruntime --with tokenizers --with huggingface-hub python "
            "tools/bench/v2l0_routing_bench.py local deberta_xsmall --download"
        )
    return "uv run python tools/bench/v2l0_routing_bench.py local slm_judge"


def to_v2s6_rows(rows: list[dict], expected: dict[str, str]) -> list[dict]:
    """Rows of the v2s6 measure child (prompt id `l0.<n>`, task `cost`) as bench rows."""
    out = []
    for r in rows:
        pid = r["prompt"].split(".", 1)[-1]
        out.append(
            {"prompt": pid, "expected": expected[pid], "label": r["label"], "ms": r.get("ms")}
        )
    return out


def _load_v2s6():
    path = Path(__file__).resolve().with_name("v2s6_decision_bench.py")
    name = "_v2l0_v2s6"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def child_measure(tier: str, models_dir: Path, slm: Path) -> dict:
    """Runs in its own process: the v2s6 child (network guard, RAM watchdog) with its task
    and prompts replaced by the L0 ones. Prints one JSON line."""
    b = _load_v2s6()
    b.TASKS = {"cost": {k: b.Criterion(k, v) for k, v in CRITERIA.items()}}
    prompts = load_prompts()
    b.PROMPTS = [
        b.Prompt("l0", i, p["text"], p["label"], p["label"]) for i, p in enumerate(prompts)
    ]
    return b._measure_child(tier, models_dir, slm)


def measure_local(
    tier: str,
    models_dir: Path,
    slm_arg: str | None,
    download: bool,
    *,
    resolver=None,
    downloader=None,
    runner=None,
) -> dict:
    """A local tier in a measuring child (v2s6: network guard, RAM watchdog, SLM loaded).
    `resolver`, `downloader` and `runner` are injected by the tests (no model, no network)."""
    resolver = resolver or _resolve_slm
    downloader = downloader or _download
    runner = runner or _run_child
    prompts = load_prompts()

    def replay(why: str, **extra) -> dict:
        return {
            "tier": tier,
            "status": "à rejouer",
            "reason": f"à rejouer par Anaël sur le PC cible ({why}) : {replay_command(tier)}",
            **extra,
            **machine_info(),
        }

    why = local_preconditions(tier, models_dir, free_ram_mb())
    fetched = None
    if why == MODEL_ABSENT and download:
        try:
            fetched = downloader(tier, models_dir)
        except Exception as exc:  # noqa: BLE001 - reported, the model stays absent
            fetched = {"errors": {"*": repr(exc)[:300]}}
        why = None if deberta_present(models_dir) else f"{MODEL_ABSENT} après --download"
    if why:
        return replay(why, download=fetched)
    slm, slm_problem = resolver(slm_arg)
    if slm is None:
        return replay(f"{slm_problem} ; ajouter --slm <chemin du GGUF du SLM par défaut>")
    argv = [sys.executable, str(Path(__file__).resolve()), "_child", tier, str(models_dir)]
    argv += [str(slm)]
    try:
        code, stdout, stderr = runner(argv, child_env(dict(os.environ), models_dir))
    except subprocess.TimeoutExpired:
        code, stdout, stderr = None, "", "délai de 1 800 s dépassé"
    line = next((s for s in reversed(stdout.splitlines()) if s.startswith("{")), "")
    try:
        raw = json.loads(line)
    except ValueError:
        return {
            "tier": tier,
            "status": "erreur",
            "reason": f"enfant de mesure sans JSON (code {code}) : {stderr[-300:]}",
            "download": fetched,
            **machine_info(),
        }
    hosts = sorted(
        {
            h
            for _e, h in raw.get("attempts") or []
            if h and not h.startswith(("127.", "localhost", "::1"))
        }
    )
    if raw.get("error") or not raw.get("rows"):
        return {
            "tier": tier,
            "status": "erreur",
            "reason": str(raw.get("error") or "aucune ligne"),
            "network_hosts": hosts,
            "download": fetched,
            **machine_info(),
        }
    expected = {f"{i}": p["label"] for i, p in enumerate(prompts)}
    ids = {f"{i}": p["id"] for i, p in enumerate(prompts)}
    rows = [dict(r, prompt=ids[r["prompt"]]) for r in to_v2s6_rows(raw["rows"], expected)]
    return {
        "tier": tier,
        "status": "measured",
        "rows": rows,
        "ram_added_mb": raw.get("rss_added_mb"),
        "rss_peak_mb": raw.get("rss_peak_mb"),
        "versions": raw.get("versions"),
        "revisions": raw.get("revisions"),
        "llama_cpp_version": raw.get("llama_cpp_version"),
        "slm_file": Path(raw["slm"]).name if raw.get("slm") else None,  # no local path
        "attempts": raw.get("attempts"),
        "network_hosts": hosts,
        "download": fetched,
        **machine_info(),
    }


# -- files and report ------------------------------------------------------------------------


def write_result(result: dict, out_dir: Path) -> Path:
    """A new timestamped file per run: nothing already written is overwritten."""
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
    path = out_dir / f"{result['tier']}-{stamp}.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=1), "utf-8")
    return path


def latest_results(out_dir: Path) -> dict[str, dict]:
    """The newest measured file of each tier (a later failed or skipped run does not hide a
    measure: it is named in `_newer_unmeasured`); a tier never measured keeps its newest
    failure. Unreadable files are listed apart, never silently dropped."""
    measured: dict[str, dict] = {}
    other: dict[str, dict] = {}
    for path in sorted(out_dir.glob("*.json")):
        try:
            data = json.loads(path.read_text("utf-8"))
        except (ValueError, UnicodeDecodeError):
            other.setdefault("_unreadable", []).append(path.name)
            continue
        tier = data.get("tier") if isinstance(data, dict) else None
        if tier not in TIERS:
            continue
        entry = {**data, "_file": path.name}
        if data.get("status") == "measured":
            measured[tier] = entry
            other.pop(tier, None)
        else:
            other[tier] = entry
    found: dict = {}
    for tier in TIERS:
        if tier in measured:
            found[tier] = measured[tier]
            if tier in other:
                found[tier]["_newer_unmeasured"] = other[tier]["_file"]
        elif tier in other:
            found[tier] = other[tier]
    if other.get("_unreadable"):
        found["_unreadable"] = other["_unreadable"]
    return found


def _pct(x) -> str:
    return "—" if x is None else f"{x:.0%}"


def build_report(
    prompts: list[dict], results: dict[str, dict], day: str, ledger: Path = LEDGER
) -> str:
    base = base_rate(prompts)
    verdicts = {}
    for tier in TIERS:
        res = results.get(tier)
        if res is None:
            res = {"status": "non lancé", "reason": "aucun relevé dans le dossier"}
            if TIERS[tier]["cloud"]:
                res = {"status": "non mesuré", "reason": "non mesuré : pas de clé"}
        verdicts[tier] = verdict(tier, res, base)
    rec = recommend(verdicts)
    lines = [
        f"# Rapport du banc de routage par tâche (L0), {day}",
        "",
        "## Ce qu'Anaël doit faire",
        "",
        "1. Valider les étiquettes et justifications des 20 prompts "
        "(`tools/bench/data/v2l0_prompts.yaml`) : ce sont des propositions de l'agent.",
        "2. Rejouer sur le PC cible les échelons « à rejouer » (commandes ci-dessous).",
        "3. Avec une clé OpenRouter et le plafond cumulé de 2 $, lancer les échelons cloud ; "
        "vérifier d'abord les identifiants de modèle et les prix (non vérifiés ici).",
        "4. Trancher les défauts de `[routing]` proposés plus bas.",
        "",
        "Commandes (PowerShell, depuis la racine du dépôt) :",
        "",
    ]
    lines += [
        f"- `{replay_command('deberta_xsmall')}`",
        f"- `{replay_command('slm_judge')}` (SLM trouvé dans le dossier des modèles de "
        "HarnessLab, sinon ajouter `--slm <chemin du GGUF>`)",
        '- `$env:OPENROUTER_API_KEY = "<clé>"; uv run python '
        "tools/bench/v2l0_routing_bench.py cloud api --spend`",
        "- `uv run python tools/bench/v2l0_routing_bench.py cloud judge_cloud --spend`",
        "- `uv run python tools/bench/v2l0_routing_bench.py report`",
        "",
        f"## Verdicts par échelon (taux de base : {base:.0%}, une réponse constante)",
        "",
        "| Échelon | Verdict | Accord | Erreurs | Latence méd. / max (ms) | RAM ajoutée | "
        "Coût / décision |",
        "|---|---|---|---|---|---|---|",
    ]
    for tier, v in verdicts.items():
        s = v.get("summary") or {}
        res = results.get(tier) or {}
        ram = res.get("ram_added_mb")
        cost = s.get("cost_per_decision_usd")
        lines.append(
            f"| {TIERS[tier]['label']} | {v['verdict']} | "
            f"{_pct(s.get('agreement'))} ({s.get('hits', '—')}/{s.get('scored', '—')}) | "
            f"{s.get('errors', '—')} | "
            f"{s.get('latency_median_ms', '—')} / {s.get('latency_max_ms', '—')} | "
            f"{'—' if ram is None else f'{ram} Mo'} | "
            f"{'—' if cost is None else f'{cost} $'} |"
        )
    lines += ["", "Raisons :", ""]
    for t, v in verdicts.items():
        paid = [r for r in (results.get(t) or {}).get("rows") or [] if "cost_usd" in r]
        extra = ""
        if paid:
            bad = sum(1 for r in paid if is_error(r))
            extra = (
                f" ; {len(paid)} appel(s) payant(s) réellement faits, {bad} sans étiquette "
                f"exploitable (modèle {results[t].get('model')}, identifiant et prix à vérifier)"
            )
        newer = (results.get(t) or {}).get("_newer_unmeasured")
        if newer:
            extra += f" ; relevé plus récent non mesuré, écarté du tableau : {newer}"
        lines.append(f"- {TIERS[t]['label']} : {v['reason']}{extra}")
    if results.get("_unreadable"):
        lines.append(
            f"- Fichiers de relevé illisibles, ignorés : {', '.join(results['_unreadable'])}"
        )
    cloud_spent, ledger_calls, ledger_bad = ledger_read(ledger)
    paid_rows = sum(
        1 for t in TIERS for r in (results.get(t) or {}).get("rows") or [] if "cost_usd" in r
    )
    ledger_note = (
        f"Journal : {ledger_calls} appel(s) payant(s), {paid_rows} dans les relevés ci-dessus"
    )
    if ledger_calls > paid_rows:
        ledger_note += (
            f" ; {ledger_calls - paid_rows} appel(s) sans relevé retenu (passage sans fichier "
            "de résultat, ou relevé plus ancien), comptés dans la dépense"
        )
    if ledger_bad:
        ledger_note += f" ; {ledger_bad} ligne(s) illisible(s) : les appels cloud sont bloqués"
    lines += [
        "",
        f"Dépense cloud cumulée (journal) : {cloud_spent} $ sur un plafond de {CEILING_USD} $.",
        ledger_note + ".",
        "Règle écrite : ses mots-clés et sa longueur ont été choisis en lisant ces mêmes 20 "
        "prompts (aucun jeu tenu à l'écart) ; son accord est donc optimiste, à confirmer sur "
        "des prompts neufs avant d'en faire le défaut.",
        "Accords sur 20 prompts : indicatifs (un prompt = 5 points). Chiffres du poste de dev, "
        "à remesurer sur le PC cible. Kev-0.8B : carte non relue ici (pas de réseau), "
        "à vérifier par Anaël avant ajout.",
        "",
        "## Recommandation de `[routing]` (proposition, à valider)",
        "",
        f'- `tier = "{rec["tier"]}"`',
        f"- `threshold = {rec['threshold']}`",
        f"- `cascade = {str(rec['cascade']).lower()}`",
        f"- Base : {rec['basis']}.",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Banc L0 du routage par tâche.")
    p.add_argument("--out-dir", default=str(DEFAULT_RESULT_DIR))
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("rule")
    pl = sub.add_parser("local")
    pl.add_argument("tier", choices=["deberta_xsmall", "slm_judge"])
    pl.add_argument("--slm")
    pl.add_argument("--models-dir", default=str(Path.home() / ".cache" / "harness-lab-bench"))
    pl.add_argument("--download", action="store_true")
    pc = sub.add_parser("cloud")
    pc.add_argument("tier", choices=["api", "judge_cloud"])
    pc.add_argument("--model")
    pc.add_argument(
        "--spend",
        action="store_true",
        help="obligatoire : autorise les appels payants (une clé présente dans l'environnement "
        "ne suffit pas)",
    )
    pr = sub.add_parser("report")
    pr.add_argument("--report-file")
    ch = sub.add_parser("_child")
    ch.add_argument("tier")
    ch.add_argument("models_dir")
    ch.add_argument("slm")
    args = p.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError, OSError):
        pass
    out_dir = Path(args.out_dir)
    if args.command == "_child":
        print(json.dumps(child_measure(args.tier, Path(args.models_dir), Path(args.slm))))
        return 0
    prompts = load_prompts()
    if args.command == "rule":
        result = measure_rule(prompts)
    elif args.command == "local":
        result = measure_local(args.tier, Path(args.models_dir), args.slm, args.download)
    elif args.command == "cloud":
        key = os.environ.get(KEY_ENV)
        if not key:
            result = {
                "tier": args.tier,
                "status": "non mesuré",
                "reason": "non mesuré : pas de clé",
                **machine_info(),
            }
        elif not args.spend:
            result = {
                "tier": args.tier,
                "status": "non mesuré",
                "reason": "non mesuré : appels payants non autorisés (ajouter --spend)",
                **machine_info(),
            }
        else:
            result = run_cloud(args.tier, prompts, openrouter_post(key), model=args.model)
            result.update(machine_info())
    else:
        text = build_report(
            prompts, latest_results(out_dir), datetime.now(UTC).strftime("%Y-%m-%d")
        )
        target = Path(args.report_file) if args.report_file else None
        if target:
            target.write_text(text, "utf-8")
            print(f"rapport écrit dans {target}")
        else:
            print(text)
        return 0
    path = write_result(result, out_dir)
    print(f"{result['tier']} : {result.get('status')} -> {path}")
    if result.get("reason"):
        print(result["reason"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
